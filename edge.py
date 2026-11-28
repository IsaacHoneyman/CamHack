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

    Cats: at the end of each tick, a link without a cat has `fail_chance` of
    a cat turning up. The cat sits on the link for a few ticks (`cat_ticks`),
    snatching pigeons that cross it, then leaves. Cats are visible to the
    player, so they can route around them, and a cat only catches pigeons that
    set off along the link after it appeared (`cat_fresh`: the pigeons already
    flying when it turned up land safely).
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
        self.fail_chance = fail_chance  # chance per tick that a cat turns up
        self.cat_ticks = 0              # ticks the current cat will keep hunting (0 = no cat)
        self.cat_fresh = False          # cat just arrived: the pigeons flying now set off before it
        self.in_transit: list[tuple[Packet, Node]] = []  # (packet, node it's heading to)

    @property
    def has_cat(self) -> bool:
        return self.cat_ticks > 0

    @property
    def failed(self) -> bool:
        """Older name for 'a cat is on this link'."""
        return self.has_cat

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

    def maybe_spawn_cat(self, stay: tuple[int, int]) -> bool:
        """Roll for a cat turning up on this (cat-free) link. Returns True if one did."""
        if self.has_cat or random.random() >= self.fail_chance:
            return False
        self.cat_ticks = random.randint(*stay)
        self.cat_fresh = True
        return True

    def __repr__(self) -> str:
        return (f"Edge({self.node_a.name} <-> {self.node_b.name}, "
                f"{len(self.in_transit)}/{self.capacity} per tick, cat={self.fail_chance})")
