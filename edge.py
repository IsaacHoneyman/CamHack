from __future__ import annotations

import math
import random
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from node import Node
    from packet import Packet


class Edge:
    """A two-way link between two nodes that carries packets.

    Capacity is shared by both directions. Each packet on the edge is
    stored with the node it is heading towards (packets only know their
    number) and how far along the edge it is, from 0.0 to 1.0.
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
        self.current_packets: dict[Packet, Node] = {}  # packet -> node it's heading to
        self.progress: dict[Packet, float] = {}        # packet -> 0.0 .. 1.0

    @property
    def length(self) -> float:
        return math.dist(self.node_a.pos, self.node_b.pos)

    def other(self, node: Node) -> Node:
        """Given one end of the edge, return the other end."""
        if node is self.node_a:
            return self.node_b
        if node is self.node_b:
            return self.node_a
        raise ValueError(f"{node!r} is not on this edge")

    def is_full(self) -> bool:
        return len(self.current_packets) >= self.capacity

    def add_packet(self, packet: Packet, sender: Node) -> bool:
        """Send a packet from `sender` to the other end. Returns False if full."""
        if self.is_full():
            return False
        self.current_packets[packet] = self.other(sender)
        self.progress[packet] = 0.0
        return True

    def remove_packet(self, packet: Packet) -> Node:
        """Take a packet off the edge and return the node it was heading to."""
        del self.progress[packet]
        return self.current_packets.pop(packet)

    def advance(self, dt: float, speed: float) -> list[Packet]:
        """Move every packet along by `speed` pixels/sec. Returns those that arrived."""
        step = speed * dt / max(self.length, 1.0)
        arrived = []
        for packet in self.progress:
            self.progress[packet] = min(1.0, self.progress[packet] + step)
            if self.progress[packet] >= 1.0:
                arrived.append(packet)
        return arrived

    def position_of(self, packet: Packet) -> tuple[float, float]:
        """Where a packet on this edge should be drawn."""
        dest = self.current_packets[packet]
        start = self.other(dest)
        t = self.progress[packet]
        return (start.x + (dest.x - start.x) * t, start.y + (dest.y - start.y) * t)

    def roll_failure(self) -> bool:
        """Returns True if a packet sent over this edge gets lost."""
        return random.random() < self.fail_chance

    def __repr__(self) -> str:
        return (f"Edge({self.node_a.name} <-> {self.node_b.name}, "
                f"{len(self.current_packets)}/{self.capacity}, fail={self.fail_chance})")
