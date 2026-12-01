"""Turn-based game rules. Call `step()` to advance the world by one tick.

Flow of a game:
  1. The level has `num_packets` packets, numbered 1..N, all at the source.
     A level can have several destinations (HQs). They are interchangeable:
     a packet counts once it reaches any of them, and its ack comes home
     from the HQ it reached.
  2. The player sends packets with `send(route, packets, ack_route=None)`:
       - `packets` is either a list of specific packet numbers, or an int
         meaning "the next N unacked packets" (never-sent ones first).
       - `ack_route` is the path the ack takes back (destination -> source).
         If omitted it is the data route reversed.
     Any un-acked packet can be sent again at any time; duplicate copies in
     flight are fine. Acked packets can't be resent.
  3. Each `step()`:
       a. healthy people may crash. They stay down until the player sends
          them a reboot pigeon (see `reboot`); they keep the pigeons they
          hold, which carry on once they're back up,
       b. packets on edges arrive. A cat sitting on a link snatches up to
          `cat_appetite` of the pigeons crossing it. Reboot pigeons are handled
          first: one reaching its target always reboots them. Pigeons that were
          already flying to someone when they fell asleep land safely and wait in
          their queue (the player couldn't have seen it coming); any pigeon that
          set off towards a person after they fell asleep (including a reboot
          pigeon passing through) is lost,
       c. every person works on their current batch,
       d. every person pushes finished packets onto edges, up to each edge's
          per-tick capacity; the rest wait. A person the player has halted (see
          `halt`) sends nothing this step; their pigeons wait,
       e. cats turn up on some cat-free links (each link's `fail_chance`) and
          stay for `cat_stay` ticks. They appear at the END of the tick, so the
          player sees them before they start hunting, and a cat only ever catches
          pigeons that set off after it appeared (the ones already flying land
          safely). A cat never lands where it would leave no cat-free path from
          source to any destination.
  4. When a data packet reaches the destination, an ack for that packet
     number is sent along its ack route, using exactly the same rules.
  5. The level is complete when every packet has been acked.

Nothing is announced when a packet is lost: the player works it out from
missing acks. Crashed people are visible (the UI shows them asleep).
"""
from __future__ import annotations

import random
from dataclasses import dataclass
from typing import Iterable

from edge import Edge
from graph import Graph
from node import Node
from packet import Packet


@dataclass
class Trip:
    """One copy of a packet travelling the network."""
    route: list[Node]
    hop: int               # index in route of the node the copy is currently at
    is_ack: bool
    ack_route: list[Node]  # route the ack will take (only used by data copies)
    is_reboot: bool = False  # a reboot pigeon heading for a crashed person (route[-1])


@dataclass
class PacketStatus:
    """Everything the player can know about one packet number."""
    number: int
    times_sent: int = 0
    last_sent: int | None = None  # tick of the most recent send
    delivered: bool = False       # some copy reached the destination
    acked: bool = False           # an ack made it back to the source


class Simulation:
    def __init__(self, graph: Graph, source: Node, dest: Node | Iterable[Node],
                 num_packets: int, *,
                 crash_chance: float = 0.0,
                 ack_timeout: int = 30,
                 cat_stay: tuple[int, int] = (2, 3),
                 cat_appetite: int = 1):
        self.graph = graph
        self.source = source
        # One or more interchangeable destinations (HQs). `dest` is the first.
        self.dests: list[Node] = [dest] if isinstance(dest, Node) else list(dest)
        self.dest = self.dests[0]
        self.num_packets = num_packets
        self.crash_chance = crash_chance  # chance per person per tick of crashing
        # Display hint only: an unacked packet older than this counts as
        # "overdue" in `timed_out`. Nothing is resent automatically.
        self.ack_timeout = ack_timeout
        self.cat_stay = cat_stay          # min/max ticks a cat hunts on a link
        self.cat_appetite = cat_appetite  # pigeons a cat can snatch per tick

        self.tick = 0
        self.packets: dict[int, PacketStatus] = {
            n: PacketStatus(n) for n in range(1, num_packets + 1)
        }
        self.delivered: set[int] = set()
        self.acked: set[int] = set()
        self.trips: dict[Packet, Trip] = {}
        self.lost = 0     # stats/debug only; the player isn't told
        self.crashes = 0  # stats/debug only
        self.reboots_sent = 0     # reboot pigeons sent (stats/debug only)
        self.halted: dict[Node, int] = {}  # person -> steps they'll keep holding their pigeons
        # What happened on the latest step, for the UI to animate:
        # (edge, packet, node it was heading to, was it an ack, its index on the edge)
        self.edge_losses: list[tuple[Edge, Packet, Node, bool, int]] = []
        self.new_cats: list[Edge] = []     # cats that turned up at the end of the step
        self.cats_left: list[Edge] = []    # cats that finished hunting this step
        self.reboot_results: list[Node] = []  # people a reboot pigeon reached this step
        self.new_acks: list[int] = []      # packet numbers acked for the first time
        self.new_deliveries: list[int] = []  # data copies that reached the destination
        self.new_delivery_hqs: list[Node] = []  # which HQ each of those reached

    # ---- queries ----

    @property
    def won(self) -> bool:
        return len(self.acked) == self.num_packets

    def force_win(self) -> None:
        """Debug/demo shortcut: mark every packet delivered and acked."""
        for n, status in self.packets.items():
            status.delivered = status.acked = True
            self.delivered.add(n)
            self.acked.add(n)

    # ---- scripted events (the tutorial uses these instead of random ones) ----

    def place_cat(self, edge: Edge, ticks: int) -> None:
        """Put a cat on `edge` right now, hunting for `ticks` ticks. Like a random cat,
        it lets the pigeons already flying along `edge` through."""
        edge.cat_ticks = max(1, ticks)
        edge.cat_fresh = True

    def crash(self, node: Node) -> None:
        """Crash `node` right now (same rules as a random crash)."""
        if node is self.source or self.is_dest(node) or node.is_down:
            return
        self.crashes += 1
        for packet in node.crash():
            self._lose(packet)
        node.slept_at = self.tick + 1  # pigeons flying to them now land safely next step

    def is_dest(self, node: Node) -> bool:
        return node in self.dests

    def unacked(self) -> list[int]:
        """Packet numbers still needing an ack: never-sent first, then oldest send first."""
        pending = [s for s in self.packets.values() if not s.acked]
        pending.sort(key=lambda s: (s.times_sent > 0, s.last_sent or 0, s.number))
        return [s.number for s in pending]

    @property
    def unsent(self) -> list[int]:
        """Packets that can be sent right now - i.e. every unacked packet.
        (Kept under this name for the UI.)"""
        return self.unacked()

    @property
    def awaiting_ack(self) -> dict[int, int]:
        """Packets sent at least once but not yet acked -> tick last sent."""
        return {s.number: s.last_sent for s in self.packets.values()
                if s.times_sent and not s.acked}

    @property
    def timed_out(self) -> int:
        """How many sent, unacked packets are older than `ack_timeout` ticks."""
        return sum(1 for t in self.awaiting_ack.values() if self.tick - t >= self.ack_timeout)

    def copies_in_flight(self, number: int) -> int:
        return sum(1 for p in self.trips if p.number == number)

    def is_ack(self, packet: Packet) -> bool:
        trip = self.trips.get(packet)
        return trip is not None and trip.is_ack

    def is_reboot(self, packet: Packet) -> bool:
        trip = self.trips.get(packet)
        return trip is not None and trip.is_reboot

    # ---- player actions ----

    def _valid_path(self, route: list[Node], start: Node, end: Node) -> bool:
        if len(route) < 2 or route[0] is not start or route[-1] is not end:
            return False
        return all(a.edge_to(b) is not None for a, b in zip(route, route[1:]))

    def valid_route(self, route: list[Node]) -> bool:
        """A data route: source -> one of the destinations along existing edges, never
        passing through another destination on the way."""
        return bool(route) and route[-1] in self.dests and \
            not any(n in self.dests for n in route[:-1]) and \
            self._valid_path(route, self.source, route[-1])

    def valid_ack_route(self, route: list[Node], dest: Node | None = None) -> bool:
        """An ack route: destination (`dest`, default any) -> source along existing edges,
        never passing through another destination on the way."""
        if not route or route[0] not in self.dests or (dest is not None and route[0] is not dest):
            return False
        if any(n in self.dests for n in route[1:]):
            return False
        return self._valid_path(route, route[0], self.source)

    def send(self, route: list[Node], packets: int | Iterable[int],
             ack_route: list[Node] | None = None) -> int:
        """Send packets down `route`, with their acks coming back on `ack_route`.

        `packets` is a list of packet numbers, or an int = next N unacked.
        The route may end at any HQ; the ack route must start from that same HQ.
        Returns how many copies were sent (acked/unknown numbers are skipped).
        """
        if ack_route is None:
            ack_route = route[::-1]
        if not self.valid_route(route) or not self.valid_ack_route(ack_route, route[-1]):
            return 0
        if self.source.is_down:
            return 0

        if isinstance(packets, int):
            numbers = self.unacked()[:max(0, packets)]
        else:
            numbers = [n for n in packets if n in self.packets and not self.packets[n].acked]

        for number in numbers:
            packet = Packet(number)
            self.trips[packet] = Trip(list(route), 0, False, list(ack_route))
            status = self.packets[number]
            status.times_sent += 1
            status.last_sent = self.tick
            self.source.outbox.append(packet)  # You don't process: pigeons leave next tick
        return len(numbers)

    def reroute(self, old: list[Node], new: list[Node], *, is_ack: bool) -> int:
        """Move pigeons following path `old` onto path `new` (e.g. a detour around a cat).

        Only copies that haven't yet gone past the point where the two paths split
        are moved; anything already beyond it carries on along `old`. With
        `is_ack=True` this moves acks, and also changes the way home for data copies
        whose ack hasn't been created yet. Returns how many copies in flight changed path.
        """
        split = 0  # index of the last node the two paths share from the start
        while split + 1 < min(len(old), len(new)) and old[split + 1] is new[split + 1]:
            split += 1
        same_start = bool(old) and bool(new) and old[0] is new[0]
        on_edges = {p for edge in self.graph.edges for p, _ in edge.in_transit}
        moved = 0
        for packet, trip in self.trips.items():
            if trip.is_reboot:
                continue  # reboot pigeons pick their own way
            if is_ack and not trip.is_ack and trip.ack_route == old and trip.route[-1] is new[0]:
                trip.ack_route = list(new)  # its ack will come home the new way (not counted)
            if trip.is_ack != is_ack or trip.route != old or not same_start:
                continue
            # At a person at/before the split, or flying a link before it: can switch.
            at_person = packet not in on_edges
            if trip.hop < split or (trip.hop == split and at_person):
                trip.route = list(new)
                if trip.ack_route and trip.ack_route[0] is not new[-1]:
                    trip.ack_route = new[::-1]  # heading to another HQ now: ack from there
                moved += 1
        return moved

    def halt(self, node: Node) -> int:
        """Halt `node` for one more step: while halted they still receive and process
        pigeons, but send nothing (their outbox waits). Halts stack: halting someone
        already halted keeps them halted a step longer. Useful to let a cat's last
        hunting ticks pass instead of rerouting. Returns how many steps they're now
        halted for."""
        self.halted[node] = self.halted.get(node, 0) + 1
        return self.halted[node]

    def reboot(self, node: Node, route: list[Node]) -> bool:
        """Send a reboot pigeon from the source to `node` along `route` (source ... node;
        the UI takes it from one of the player's routes). Reboot pigeons jump every
        queue: they skip processing and leave before anything else. When it reaches
        `node` they're rebooted (the UI calls it "awaken"), which always works: they
        come back up, keeping what they hold. Like any pigeon, cats can catch it and a
        crashed person on the way loses it. Only crashed (asleep) people can be
        rebooted. Returns False (nothing sent) for someone awake, the source /
        destination, a bad route, or if a reboot pigeon is already on its way to them."""
        if node is self.source or node in self.dests or node.reboot_pending or not node.is_down:
            return False
        if not self._valid_path(route, self.source, node):
            return False
        route = list(route)
        packet = Packet(0)  # reboot pigeons have no packet number
        self.trips[packet] = Trip(route, 0, False, [], is_reboot=True)
        node.reboot_pending = True
        self.source.outbox.appendleft(packet)
        self.reboots_sent += 1
        return True

    def step(self) -> None:
        # Stepping after every packet is acked is allowed: the tutorial keeps the world
        # running to finish its lessons (e.g. a reboot pigeon still has to fly). The UI
        # stops stepping once the level's win screen is up.
        self.tick += 1
        self.edge_losses = []
        self.new_cats = []
        self.cats_left = []
        self.reboot_results = []
        self.new_acks = []
        self.new_deliveries = []
        self.new_delivery_hqs = []

        # a. crashes
        self._update_nodes()

        # b. arrivals (cats snatch some). Reboot pigeons go first, so a person
        #    who comes back up also catches everything else arriving this tick.
        landed: list[tuple[Packet, Node]] = []
        for edge in self.graph.edges:
            arrived = edge.deliver()
            eaten: set[int] = set()
            if edge.has_cat and arrived and not edge.cat_fresh:  # fresh cat: these set off before it
                k = min(self.cat_appetite, len(arrived))
                eaten = set(random.sample(range(len(arrived)), k))
            for i, (packet, node) in enumerate(arrived):
                if i in eaten:
                    self.edge_losses.append((edge, packet, node, self.is_ack(packet), i))
                    self._lose(packet)
                else:
                    landed.append((packet, node))
            if edge.has_cat:
                edge.cat_ticks -= 1
                edge.cat_fresh = False
                if not edge.has_cat:
                    self.cats_left.append(edge)
        landed.sort(key=lambda pn: not self.is_reboot(pn[0]))  # stable: reboots first
        for packet, node in landed:
            if self.is_reboot(packet):
                self._reboot_arrives(packet, node)
                continue
            if node.is_down:
                node.stuck_count += 1  # looks like it's piling up in their queue
                if self.tick <= node.slept_at:  # already flying when they showed as asleep: kept
                    self.trips[packet].hop += 1
                    node.receive(packet)  # waits in their queue until they're woken
                else:
                    self._lose(packet)
                continue
            self.trips[packet].hop += 1
            if node is self.source:
                self._finished_processing(node, packet)  # acks land home instantly
            else:
                node.receive(packet)

        # c. processing
        for node in self.graph.nodes.values():
            if not node.is_down:
                for packet in node.process():
                    self._finished_processing(node, packet)

        # d. sending (halted people hold everything this step)
        for node in self.graph.nodes.values():
            if not node.is_down and node not in self.halted:
                self._send_outbox(node)
        # each halt lasts one step; stacked halts count down
        self.halted = {node: n - 1 for node, n in self.halted.items() if n > 1}

        # e. new cats turn up (visible now, hunting from next tick). A cat never
        #    lands where it would leave no cat-free way between source and any dest,
        #    so there is always a route the player can switch to.
        edges = list(self.graph.edges)
        random.shuffle(edges)  # no line is always first in line for a cat
        for edge in edges:
            if edge.maybe_spawn_cat(self.cat_stay):
                if self._cat_free_path_exists():
                    self.new_cats.append(edge)
                else:
                    edge.cat_ticks = 0  # shooed away: it would have cut everyone off

    def _cat_free_path_exists(self) -> bool:
        """Is there a path from source to some dest that crosses no cat?"""
        seen, frontier = {self.source}, [self.source]
        while frontier:
            node = frontier.pop()
            for edge in node.edges:
                nxt = edge.other(node)
                if not edge.has_cat and nxt not in seen:
                    seen.add(nxt)
                    frontier.append(nxt)
        return any(d in seen for d in self.dests)

    def _finished_processing(self, node: Node, packet: Packet) -> None:
        trip = self.trips[packet]
        if trip.hop < len(trip.route) - 1:
            node.outbox.append(packet)
            return

        # Reached the end of its route.
        del self.trips[packet]
        status = self.packets[packet.number]
        if not trip.is_ack:
            status.delivered = True
            self.delivered.add(packet.number)
            self.new_deliveries.append(packet.number)
            self.new_delivery_hqs.append(node)
            ack = Packet(packet.number)
            ack_route = trip.ack_route if trip.ack_route[0] is node else trip.route[::-1]
            self.trips[ack] = Trip(ack_route, 0, True, [])
            node.outbox.append(ack)
        elif not status.acked:
            status.acked = True
            self.acked.add(packet.number)
            self.new_acks.append(packet.number)

    def _send_outbox(self, node: Node) -> None:
        waiting = []
        for packet in node.outbox:
            trip = self.trips[packet]
            edge = node.edge_to(trip.route[trip.hop + 1])
            if not edge.send(packet, node):
                waiting.append(packet)
        node.outbox.clear()
        node.outbox.extend(waiting)

    def _lose(self, packet: Packet) -> None:
        trip = self.trips.pop(packet, None)
        if trip is not None and trip.is_reboot:
            trip.route[-1].reboot_pending = False  # never got there: player can resend
            return
        self.lost += 1

    def _reboot_arrives(self, packet: Packet, node: Node) -> None:
        """A reboot pigeon lands. At its target it reboots them (always works) and is
        used up. Passing through a crashed person it's lost like any other pigeon;
        at a healthy one it jumps straight to the front of their outbox."""
        trip = self.trips[packet]
        if node is trip.route[-1]:
            del self.trips[packet]
            node.reboot_pending = False
            if node.is_down:
                node.recover()
            self.reboot_results.append(node)
            return
        if node.is_down and self.tick > node.slept_at:
            node.stuck_count += 1
            self._lose(packet)
            return
        trip.hop += 1
        node.outbox.appendleft(packet)  # (asleep, but it was already flying: it waits for them)

    def _update_nodes(self) -> None:
        for node in self.graph.nodes.values():
            if node is self.source or node in self.dests or node.is_down:
                continue
            if self.crash_chance > 0 and random.random() < self.crash_chance:
                self.crashes += 1
                for packet in node.crash():
                    self._lose(packet)
                # Everything landing this tick or next was already flying (or set off later in
                # this same step) before the player could see them asleep: it all lands safely.
                node.slept_at = self.tick + 1
