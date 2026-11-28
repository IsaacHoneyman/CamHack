"""Game rules: moving packets, losses, crashes, acks and scoring.

Packets only know their number, so everything else about a packet's
journey (its route, whether it's an ack, when it was sent) lives here.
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
    hop: int          # index in route of the node the packet is at / last left
    is_ack: bool
    sent_at: float


class Simulation:
    def __init__(self, graph: Graph, source: Node, dest: Node, *,
                 packet_speed: float = 150.0,
                 crash_rate: float = 0.01,
                 reboot_time: tuple[float, float] = (6.0, 15.0),
                 latency_threshold: float = 12.0,
                 ack_timeout: float = 30.0):
        self.graph = graph
        self.source = source
        self.dest = dest
        self.packet_speed = packet_speed        # pixels per second
        self.crash_rate = crash_rate            # chance per node per second
        self.reboot_time = reboot_time          # seconds a crashed node stays down
        self.latency_threshold = latency_threshold
        self.ack_timeout = ack_timeout          # give up waiting after this long

        self.time = 0.0
        self.trips: dict[Packet, Trip] = {}
        self.reboot_timers: dict[Node, float] = {}
        self.awaiting_ack: dict[int, float] = {}  # packet number -> time sent
        self.next_number = 1
        self.sent = 0
        self.acked = 0
        self.timed_out = 0
        self.score = 0
        self.last_ack: tuple[int, float, int] | None = None  # (number, latency, points)

    # ---- player actions ----

    def valid_route(self, route: list[Node]) -> bool:
        if len(route) < 2 or route[0] is not self.source or route[-1] is not self.dest:
            return False
        return all(a.edge_to(b) is not None for a, b in zip(route, route[1:]))

    def send(self, route: list[Node]) -> Packet | None:
        if not self.valid_route(route):
            return None
        packet = Packet(self.next_number)
        self.next_number += 1
        self.trips[packet] = Trip(list(route), 0, False, self.time)
        self.awaiting_ack[packet.number] = self.time
        self.source.receive(packet)
        self.sent += 1
        return packet

    # ---- simulation step ----

    def tick(self, dt: float) -> None:
        self.time += dt
        self._update_crashes(dt)

        for edge in self.graph.edges:
            for packet in edge.advance(dt, self.packet_speed):
                arrived_at = edge.remove_packet(packet)
                if edge.roll_failure() or arrived_at.is_down:
                    self._lose(packet)
                    continue
                self.trips[packet].hop += 1
                arrived_at.receive(packet)

        for node in self.graph.nodes.values():
            self._forward(node)

        expired = [n for n, t in self.awaiting_ack.items() if self.time - t > self.ack_timeout]
        for number in expired:
            del self.awaiting_ack[number]
            self.timed_out += 1

    def _forward(self, node: Node) -> None:
        """Push packets out of a node's queue onto their next edge, in order."""
        while node.current_packets:
            packet = node.current_packets[0]
            trip = self.trips[packet]
            if trip.hop == len(trip.route) - 1:
                node.current_packets.popleft()
                self._arrive(packet)
                continue
            edge = node.edge_to(trip.route[trip.hop + 1])
            if not edge.add_packet(packet, node):
                break  # next link is full: this packet (and those behind it) wait
            node.current_packets.popleft()

    def _arrive(self, packet: Packet) -> None:
        trip = self.trips.pop(packet)
        if not trip.is_ack:
            # Final node got the data; send an ack back the way it came.
            ack = Packet(packet.number)
            self.trips[ack] = Trip(trip.route[::-1], 0, True, trip.sent_at)
            trip.route[-1].receive(ack)
            return

        latency = self.time - trip.sent_at
        self.awaiting_ack.pop(packet.number, None)
        self.acked += 1
        if latency <= self.latency_threshold:
            points = 100
        else:
            points = max(10, int(100 - (latency - self.latency_threshold) * 10))
        self.score += points
        self.last_ack = (packet.number, latency, points)

    def _lose(self, packet: Packet) -> None:
        # The player is never told; they only notice the missing ack.
        self.trips.pop(packet, None)

    def _update_crashes(self, dt: float) -> None:
        for node in self.graph.nodes.values():
            if node is self.source or node is self.dest:
                continue
            if node.is_down:
                self.reboot_timers[node] -= dt
                if self.reboot_timers[node] <= 0:
                    node.recover()
                    del self.reboot_timers[node]
            elif random.random() < self.crash_rate * dt:
                for packet in node.crash():
                    self._lose(packet)
                self.reboot_timers[node] = random.uniform(*self.reboot_time)

    def is_ack(self, packet: Packet) -> bool:
        trip = self.trips.get(packet)
        return trip is not None and trip.is_ack
