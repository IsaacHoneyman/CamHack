from __future__ import annotations

from edge import Edge
from node import Node


class Graph:
    """The whole network: nodes by name, plus every edge."""

    def __init__(self):
        self.nodes: dict[str, Node] = {}
        self.edges: list[Edge] = []

    def add_node(self, name: str) -> Node:
        if name in self.nodes:
            raise ValueError(f"node {name!r} already exists")
        node = Node(name)
        self.nodes[name] = node
        return node

    def connect(self, a: str, b: str, capacity: int, fail_chance: float) -> Edge:
        """Create a two-way edge between nodes named `a` and `b`."""
        node_a, node_b = self.nodes[a], self.nodes[b]
        if node_a.edge_to(node_b) is not None:
            raise ValueError(f"{a} and {b} are already connected")
        edge = Edge(node_a, node_b, capacity, fail_chance)
        node_a.add_edge(edge)
        node_b.add_edge(edge)
        self.edges.append(edge)
        return edge

    def get_edge(self, a: str, b: str) -> Edge | None:
        return self.nodes[a].edge_to(self.nodes[b])

    def __repr__(self) -> str:
        return f"Graph({len(self.nodes)} nodes, {len(self.edges)} edges)"
