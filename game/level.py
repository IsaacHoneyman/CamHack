from __future__ import annotations

from game.models import Edge, NetworkGraph, Node


def create_default_network() -> NetworkGraph:
    """Create a starter coastal-relay network of people and airwave edges."""
    nodes = {
        "A": Node("A", "Ada", 0.10, 0.50, process_time=0.4, role="source"),
        "B": Node("B", "Ben", 0.31, 0.22, process_time=0.7, role="relay"),
        "C": Node("C", "Cara", 0.33, 0.54, process_time=1.3, role="relay"),
        "D": Node("D", "Dan", 0.32, 0.82, process_time=0.6, role="relay"),
        "E": Node("E", "Eli", 0.60, 0.24, process_time=1.1, role="relay"),
        "F": Node("F", "Fay", 0.58, 0.58, process_time=0.5, role="relay"),
        "G": Node("G", "Gus", 0.66, 0.84, process_time=1.5, role="relay"),
        "H": Node("H", "Hana", 0.89, 0.48, process_time=0.4, role="destination"),
    }

    edges = [
        Edge("e1", "A", "B", capacity=3, travel_time=1.0),
        Edge("e2", "A", "C", capacity=2, travel_time=0.9),
        Edge("e3", "A", "D", capacity=2, travel_time=1.1),
        Edge("e4", "B", "C", capacity=1, travel_time=0.8),
        Edge("e5", "B", "E", capacity=2, travel_time=1.1),
        Edge("e6", "C", "F", capacity=3, travel_time=0.9),
        Edge("e7", "D", "F", capacity=2, travel_time=1.0),
        Edge("e8", "D", "G", capacity=3, travel_time=1.2),
        Edge("e9", "E", "F", capacity=1, travel_time=0.8),
        Edge("e10", "E", "H", capacity=2, travel_time=1.1),
        Edge("e11", "F", "H", capacity=3, travel_time=1.2),
        Edge("e12", "G", "H", capacity=2, travel_time=1.3),
    ]

    return NetworkGraph(nodes=nodes, edges=edges)
