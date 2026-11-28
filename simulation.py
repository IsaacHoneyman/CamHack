"""Turn-based game rules. Call `step()` to advance the world by one tick.

Flow of a game:
  1. The source person starts holding `num_packets` unsent packets.
  2. The player calls `send(route, count)` as many times as they like, each
     sending `count` of the unsent packets down that route.
  3. Each `step()`:
       a. packets on edges arrive (or are lost to the edge's fail chance, or
          because the person they reach is down),
       b. every person works on their current batch,
       c. every person pushes finished packets onto edges, up to each edge's
          per-tick capacity; the rest wait,
       d. packets whose ack hasn't come back within `ack_timeout` ticks go
          back into the source's unsent pile so they can be resent.
  4. When a data packet reaches the destination, an ack is sent back along
     the reverse route, using exactly the same rules.
  5. The player wins when every packet has been acked.

Packets only know their number; their route etc. lives here in `trips`.
"""
from __future__ import annotations

import random
from dataclasses import dataclass

from graph import Graph
from node import Node
from packet import Packet


@dataclass
class Trip:
    route: list[Node]
    hop: int        # index in route of the node the packet is currently at
    is_ack: bool


class Simulation:
    def __init__(self, graph: Graph, source: Node, dest: Node, num_packets: int, *,
                 ack_timeout: int = 30,
                 crash_chance: float = 0.0,
                 reboot_ticks: tuple[int, int] = (3, 8)):
        self.graph = graph
        self.source = source
        self.dest = dest
        self.num_packets = num_packets
        self.ack_timeout = ack_timeout      # ticks before an un-acked packet is resendable
        self.crash_chance = crash_chance    # chance per person per tick of going down
        self.reboot_ticks = reboot_ticks    # how long a crashed person stays down

        self.tick = 0
        self.unsent: list[int] = list(range(1, num_packets + 1))
        self.awaiting_ack: dict[int, int] = {}   # packet number -> tick it was sent
        self.delivered: set[int] = set()         # numbers that reached the destination
        self.acked: set[int] = set()
        self.trips: dict[Packet, Trip] = {}
        self.reboot_timers: dict[Node, int] = {}
        self.lost = 0        # for debugging/stats only; the player isn't told
        self.timed_out = 0

    # ---- player actions ----

    def valid_route(self, route: list[Node]) -> bool:
        if len(route) < 2 or route[0] is not self.source or route[-1] is not self.dest:
            return False
        return all(a.edge_to(b) is not None for a, b in zip(route, route[1:]))

    def send(self, route: list[Node], count: int) -> int:
        """Send up to `count` unsent packets down `route`. Returns how many went."""
        if not self.valid_route(route) or self.source.is_down:
            return 0
        sent = 0
        while sent < count and self.unsent:
            number = self.unsent.pop(0)
            packet = Packet(number)
            self.trips[packet] = Trip(list(route), 0, False)
            self.awaiting_ack[number] = self.tick
            self.source.receive(packet)
            sent += 1
        return sent

    @property
    def won(self) -> bool:
        return len(self.acked) == self.num_packets

    # ---- simulation ----

    def step(self) -> None:
        if self.won:
            return
        self.tick += 1
        self._update_crashes()

        # a. arrivals
        for edge in self.graph.edges:
            for packet, node in edge.deliver():
                if edge.roll_failure() or node.is_down:
                    self._lose(packet)
                    continue
                self.trips[packet].hop += 1
                node.receive(packet)

        # b. processing
        for node in self.graph.nodes.values():
            if node.is_down:
                continue
            for packet in node.process():
                self._finished_processing(node, packet)

        # c. sending
        for node in self.graph.nodes.values():
            if not node.is_down:
                self._send_outbox(node)

        # d. timeouts
        for number, sent_at in list(self.awaiting_ack.items()):
            if self.tick - sent_at >= self.ack_timeout:
                del self.awaiting_ack[number]
                self.unsent.append(number)
                self.timed_out += 1

    def _finished_processing(self, node: Node, packet: Packet) -> None:
        trip = self.trips[packet]
        if trip.hop < len(trip.route) - 1:
            node.outbox.append(packet)
            return

        # Reached the end of its route.
        del self.trips[packet]
        if not trip.is_ack:
            self.delivered.add(packet.number)
            ack = Packet(packet.number)
            self.trips[ack] = Trip(trip.route[::-1], 0, True)
            node.outbox.append(ack)
        elif packet.number not in self.acked:
            self.acked.add(packet.number)
            self.awaiting_ack.pop(packet.number, None)
            if packet.number in self.unsent:  # ack came back after timing out
                self.unsent.remove(packet.number)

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

    def _update_crashes(self) -> None:
        if self.crash_chance <= 0:
            return
        for node in self.graph.nodes.values():
            if node is self.source or node is self.dest:
                continue
            if node.is_down:
                self.reboot_timers[node] -= 1
                if self.reboot_timers[node] <= 0:
                    node.recover()
                    del self.reboot_timers[node]
            elif random.random() < self.crash_chance:
                for packet in node.crash():
                    self._lose(packet)
                self.reboot_timers[node] = random.randint(*self.reboot_ticks)

    def is_ack(self, packet: Packet) -> bool:
        trip = self.trips.get(packet)
        return trip is not None and trip.is_ack
