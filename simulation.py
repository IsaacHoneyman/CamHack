"""Turn-based game rules. Call `step()` to advance the world by one tick.

Flow of a game:
  1. The level has `num_packets` packets, numbered 1..N, all at the source.
  2. The player sends packets with `send(route, packets, ack_route=None)`:
       - `packets` is either a list of specific packet numbers, or an int
         meaning "the next N unacked packets" (never-sent ones first).
       - `ack_route` is the path the ack takes back (destination -> source).
         If omitted it is the data route reversed.
     Any un-acked packet can be sent again at any time; duplicate copies in
     flight are fine. Acked packets can't be resent.
  3. Each `step()`:
       a. every edge rolls whether it fails this tick (back up next tick),
       b. reboots requested last tick are attempted (they only sometimes work,
          see `reboot_chances`); healthy people may crash (they stay down
          until the player calls `reboot(node)` and it succeeds),
       c. packets on edges arrive - or are lost if the edge failed this tick
          or the person they reach is down,
       d. every person works on their current batch,
       e. every person pushes finished packets onto edges, up to each edge's
          per-tick capacity; the rest wait.
  4. When a data packet reaches the destination, an ack for that packet
     number is sent along its ack route, using exactly the same rules.
  5. The level is complete when every packet has been acked.

Nothing is announced when a packet is lost or a person crashes: the player
works it out from missing acks.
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


@dataclass
class PacketStatus:
    """Everything the player can know about one packet number."""
    number: int
    times_sent: int = 0
    last_sent: int | None = None  # tick of the most recent send
    delivered: bool = False       # some copy reached the destination
    acked: bool = False           # an ack made it back to the source


class Simulation:
    def __init__(self, graph: Graph, source: Node, dest: Node, num_packets: int, *,
                 crash_chance: float = 0.0,
                 reboot_chances: tuple[float, ...] = (0.5, 0.75, 0.9, 1.0),
                 ack_timeout: int = 30):
        self.graph = graph
        self.source = source
        self.dest = dest
        self.num_packets = num_packets
        self.crash_chance = crash_chance  # chance per person per tick of crashing
        # Success chance of the 1st, 2nd, 3rd... reboot attempt during one outage.
        # The last value is used for every attempt after that.
        self.reboot_chances = reboot_chances
        # Display hint only: an unacked packet older than this counts as
        # "overdue" in `timed_out`. Nothing is resent automatically.
        self.ack_timeout = ack_timeout

        self.tick = 0
        self.packets: dict[int, PacketStatus] = {
            n: PacketStatus(n) for n in range(1, num_packets + 1)
        }
        self.delivered: set[int] = set()
        self.acked: set[int] = set()
        self.trips: dict[Packet, Trip] = {}
        self.lost = 0     # stats/debug only; the player isn't told
        self.crashes = 0  # stats/debug only
        self.reboot_attempts = 0  # stats/debug only
        # Copies lost to a failed link on the latest step, for the UI's cat animation:
        # (edge, packet, node it was heading to, was it an ack)
        self.edge_losses: list[tuple[Edge, Packet, Node, bool]] = []

    # ---- queries ----

    @property
    def won(self) -> bool:
        return len(self.acked) == self.num_packets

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

    # ---- player actions ----

    def _valid_path(self, route: list[Node], start: Node, end: Node) -> bool:
        if len(route) < 2 or route[0] is not start or route[-1] is not end:
            return False
        return all(a.edge_to(b) is not None for a, b in zip(route, route[1:]))

    def valid_route(self, route: list[Node]) -> bool:
        """A data route: source -> destination along existing edges."""
        return self._valid_path(route, self.source, self.dest)

    def valid_ack_route(self, route: list[Node]) -> bool:
        """An ack route: destination -> source along existing edges."""
        return self._valid_path(route, self.dest, self.source)

    def send(self, route: list[Node], packets: int | Iterable[int],
             ack_route: list[Node] | None = None) -> int:
        """Send packets down `route`, with their acks coming back on `ack_route`.

        `packets` is a list of packet numbers, or an int = next N unacked.
        Returns how many copies were sent (acked/unknown numbers are skipped).
        """
        if ack_route is None:
            ack_route = route[::-1]
        if not self.valid_route(route) or not self.valid_ack_route(ack_route):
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
            self.source.receive(packet)
        return len(numbers)

    def reboot(self, node: Node) -> bool:
        """Request a reboot, attempted on the next tick. Each attempt during an
        outage is more likely to work (`reboot_chances`); if it fails the person
        stays down and must be rebooted again. Rebooting a healthy person takes
        them down now and drops what they hold. Returns False if a reboot is
        already pending."""
        if node.reboot_pending:
            return False
        for packet in node.request_reboot():
            self._lose(packet)
        return True

    def reboot_chance(self, node: Node) -> float:
        """Chance the next reboot attempt on `node` succeeds."""
        i = min(node.reboot_attempts, len(self.reboot_chances) - 1)
        return self.reboot_chances[i]

    # ---- simulation ----

    def step(self) -> None:
        if self.won:
            return
        self.tick += 1
        self.edge_losses = []

        # a. edge failures for this tick
        for edge in self.graph.edges:
            edge.roll_failure()

        # b. reboots and crashes
        self._update_nodes()

        # c. arrivals
        for edge in self.graph.edges:
            for packet, node in edge.deliver():
                if edge.failed:
                    self.edge_losses.append((edge, packet, node, self.is_ack(packet)))
                    self._lose(packet)
                    continue
                if node.is_down:
                    node.stuck_count += 1  # looks like it's piling up in their queue
                    self._lose(packet)
                    continue
                self.trips[packet].hop += 1
                node.receive(packet)

        # d. processing
        for node in self.graph.nodes.values():
            if not node.is_down:
                for packet in node.process():
                    self._finished_processing(node, packet)

        # e. sending
        for node in self.graph.nodes.values():
            if not node.is_down:
                self._send_outbox(node)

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
            ack = Packet(packet.number)
            self.trips[ack] = Trip(trip.ack_route, 0, True, [])
            node.outbox.append(ack)
        elif not status.acked:
            status.acked = True
            self.acked.add(packet.number)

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
        self.trips.pop(packet, None)
        self.lost += 1

    def _update_nodes(self) -> None:
        for node in self.graph.nodes.values():
            if node.reboot_pending:
                node.reboot_pending = False
                chance = self.reboot_chance(node)
                node.reboot_attempts += 1
                self.reboot_attempts += 1
                if random.random() < chance:
                    node.recover()
                continue  # a node that just rebooted doesn't also crash this tick
            if node is self.source or node is self.dest or node.is_down:
                continue
            if self.crash_chance > 0 and random.random() < self.crash_chance:
                self.crashes += 1
                for packet in node.crash():
                    self._lose(packet)
