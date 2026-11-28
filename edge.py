from __future__ import annotations

import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from node import Node
    from packet import Packet


class Edge:
    """A two-way link between two people.

    `capacity` is how many packets the edge can carry per tick, shared by
    both directions. A packet sent on tick t arrives on tick t + 1.

    Each tick the edge has `fail_chance` of failing *for that tick only*:
    every packet arriving over it that tick is lost. It works again next tick.
    """

    def __init__(self, node_a: Node, node_b: Node, capacity: int, fail_chance: float):
        if node_a is node_b:
            raise ValueError("an edge must connect two different nodes")
        if capacity < 1:
            raise ValueError("capacity must be at least 1")
        if not 0.0 <= fail_chance <= 1.0:
            raise ValueError("fail_chance must be between 0 and 1")

        self.node_a = node_a
        self.node_b = node_b
        self.capacity = capacity
        self.fail_chance = fail_chance
        self.failed = False  # True if the edge is down for the current tick
        self.in_transit: list[tuple[Packet, Node]] = []  # (packet, node it's heading to)

    @property
    def current_packets(self) -> list[Packet]:
        return [packet for packet, _ in self.in_transit]

    def other(self, node: Node) -> Node:
        if node is self.node_a:
            return self.node_b
        if node is self.node_b:
            return self.node_a
        raise ValueError(f"{node!r} is not on this edge")

    def has_room(self) -> bool:
        return len(self.in_transit) < self.capacity

    def send(self, packet: Packet, sender: Node) -> bool:
        """Put a packet on the edge this tick. Returns False if at capacity."""
        if not self.has_room():
            return False
        self.in_transit.append((packet, self.other(sender)))
        return True

    def deliver(self) -> list[tuple[Packet, Node]]:
        """Empty the edge, returning (packet, destination) for everything on it."""
        arrived, self.in_transit = self.in_transit, []
        return arrived

    def roll_failure(self) -> bool:
        """Decide whether the edge is down for this tick."""
        self.failed = random.random() < self.fail_chance
        return self.failed

    def __repr__(self) -> str:
        return (f"Edge({self.node_a.name} <-> {self.node_b.name}, "
                f"{len(self.in_transit)}/{self.capacity} per tick, fail={self.fail_chance})")
