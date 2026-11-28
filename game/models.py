from __future__ import annotations

from dataclasses import dataclass, field
from typing import Literal

NodeRole = Literal["source", "relay", "destination"]
LinkStatus = Literal["healthy", "degraded", "failed"]


@dataclass
class Node:
    """Represents a person acting as a network node."""

    id: str
    name: str
    x: float  # Normalized [0, 1] inside graph viewport
    y: float  # Normalized [0, 1] inside graph viewport
    process_time: float = 0.8
    role: NodeRole = "relay"
    status: LinkStatus = "healthy"
    queue_count: int = 0


@dataclass
class Edge:
    """Represents a wireless airwave link between two people."""

    id: str
    u: str
    v: str
    capacity: int = 2
    travel_time: float = 1.0
    active_load: int = 0
    status: LinkStatus = "healthy"

    def connects(self, a: str, b: str) -> bool:
        return (self.u == a and self.v == b) or (self.u == b and self.v == a)

    def other(self, node_id: str) -> str | None:
        if self.u == node_id:
            return self.v
        if self.v == node_id:
            return self.u
        return None


@dataclass
class TestPigeon:
    """Lightweight animated pigeon packet used to preview routes in the UI."""

    route: list[str]
    hop_index: int = 0
    edge_progress: float = 0.0
    processing_remaining: float = 0.0
    delivered: bool = False


@dataclass
class NetworkGraph:
    """Container for nodes and edges with adjacency helpers."""

    nodes: dict[str, Node] = field(default_factory=dict)
    edges: list[Edge] = field(default_factory=list)

    def get_edge(self, a: str, b: str) -> Edge | None:
        for edge in self.edges:
            if edge.connects(a, b):
                return edge
        return None

    def edges_for(self, node_id: str) -> list[Edge]:
        return [e for e in self.edges if e.u == node_id or e.v == node_id]

    def neighbors(self, node_id: str) -> list[Node]:
        result: list[Node] = []
        for edge in self.edges_for(node_id):
            other_id = edge.other(node_id)
            if other_id and other_id in self.nodes:
                result.append(self.nodes[other_id])
        return result

    def source_node(self) -> Node | None:
        for node in self.nodes.values():
            if node.role == "source":
                return node
        return None

    def destination_node(self) -> Node | None:
        for node in self.nodes.values():
            if node.role == "destination":
                return node
        return None
