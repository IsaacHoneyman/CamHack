from __future__ import annotations

from collections import deque
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from edge import Edge
    from packet import Packet


class Node:
    """A person in the network. Holds packets and knows its own edges."""

    def __init__(self, name: str):
        self.name = name
        self.current_packets: deque[Packet] = deque()
        self.edges: list[Edge] = []  # adjacency list
        self.is_down = False  # hidden from the player; they have to work it out

    def add_edge(self, edge: Edge) -> None:
        if edge not in self.edges:
            self.edges.append(edge)

    def neighbours(self) -> list[Node]:
        return [edge.other(self) for edge in self.edges]

    def edge_to(self, other: Node) -> Edge | None:
        """The edge connecting this node to `other`, or None if not adjacent."""
        for edge in self.edges:
            if edge.other(self) is other:
                return edge
        return None

    def receive(self, packet: Packet) -> None:
        self.current_packets.append(packet)

    def crash(self) -> None:
        """Node goes down and loses everything it was holding."""
        self.is_down = True
        self.current_packets.clear()

    def recover(self) -> None:
        self.is_down = False

    def __repr__(self) -> str:
        return f"Node({self.name})"
