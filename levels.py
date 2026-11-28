from __future__ import annotations

from dataclasses import dataclass

from graph import Graph
from node import Node


@dataclass
class Level:
    name: str
    graph: Graph
    source: Node
    dest: Node
    duration: float            # seconds
    latency_threshold: float   # round trip (send -> ack) for full points
    crash_rate: float          # chance per node per second of going down


def level_one() -> Level:
    g = Graph()
    nodes = {
        "You":  (80, 390),
        "Ana":  (250, 200),
        "Ben":  (250, 390),
        "Cleo": (250, 580),
        "Dev":  (470, 150),
        "Eli":  (470, 390),
        "Fay":  (470, 610),
        "Gus":  (690, 260),
        "Hana": (690, 520),
        "HQ":   (900, 390),
    }
    for name, (x, y) in nodes.items():
        g.add_node(name, x, y)

    # (a, b, capacity, fail_chance)
    links = [
        ("You", "Ana", 2, 0.05),
        ("You", "Ben", 3, 0.02),
        ("You", "Cleo", 2, 0.05),
        ("Ana", "Ben", 1, 0.10),
        ("Ben", "Cleo", 1, 0.10),
        ("Ana", "Dev", 2, 0.15),
        ("Ben", "Eli", 2, 0.05),
        ("Cleo", "Fay", 3, 0.05),
        ("Dev", "Eli", 1, 0.10),
        ("Eli", "Fay", 1, 0.10),
        ("Dev", "Gus", 3, 0.05),
        ("Eli", "Gus", 1, 0.25),
        ("Eli", "Hana", 2, 0.05),
        ("Fay", "Hana", 2, 0.10),
        ("Gus", "HQ", 3, 0.02),
        ("Hana", "HQ", 2, 0.05),
    ]
    for a, b, cap, fail in links:
        g.connect(a, b, cap, fail)

    return Level(
        name="Level 1: First Wave",
        graph=g,
        source=g.nodes["You"],
        dest=g.nodes["HQ"],
        duration=120.0,
        latency_threshold=12.0,
        crash_rate=0.01,
    )
