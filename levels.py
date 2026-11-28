from __future__ import annotations

from dataclasses import dataclass

from graph import Graph
from node import Node
from simulation import Simulation


@dataclass
class Level:
    name: str
    graph: Graph
    source: Node
    dest: Node
    num_packets: int
    ack_timeout: int       # ticks before an unacked packet shows as overdue (display only)
    crash_chance: float    # per person per tick
    # success chance of 1st, 2nd, 3rd, 4th+ reboot attempt (placeholder values)
    reboot_chances: tuple[float, ...] = (0.5, 0.75, 0.9, 1.0)

    def new_simulation(self) -> Simulation:
        return Simulation(self.graph, self.source, self.dest, self.num_packets,
                          ack_timeout=self.ack_timeout, crash_chance=self.crash_chance,
                          reboot_chances=self.reboot_chances)


def level_one() -> Level:
    g = Graph()
    # name: (packets per tick, x, y)
    people = {
        "You":  (3.0, 80, 390),
        "Ana":  (1.0, 250, 200),
        "Ben":  (2.0, 250, 390),
        "Cleo": (0.5, 250, 580),
        "Dev":  (1.5, 470, 150),
        "Eli":  (1.0, 470, 390),
        "Fay":  (2.0, 470, 610),
        "Gus":  (1.0, 690, 260),
        "Hana": (1.5, 690, 520),
        "HQ":   (3.0, 900, 390),
    }
    for name, (rate, x, y) in people.items():
        g.add_node(name, rate, x, y)

    # (a, b, packets per tick, chance per tick the link is down for that tick)
    links = [
        ("You", "Ana", 2, 0.08),
        ("You", "Ben", 3, 0.05),
        ("You", "Cleo", 2, 0.08),
        ("Ana", "Ben", 1, 0.15),
        ("Ben", "Cleo", 1, 0.15),
        ("Ana", "Dev", 2, 0.20),
        ("Ben", "Eli", 2, 0.08),
        ("Cleo", "Fay", 3, 0.08),
        ("Dev", "Eli", 1, 0.15),
        ("Eli", "Fay", 1, 0.15),
        ("Dev", "Gus", 3, 0.08),
        ("Eli", "Gus", 1, 0.30),
        ("Eli", "Hana", 2, 0.08),
        ("Fay", "Hana", 2, 0.15),
        ("Gus", "HQ", 3, 0.05),
        ("Hana", "HQ", 2, 0.08),
    ]
    for a, b, cap, fail in links:
        g.connect(a, b, cap, fail)

    return Level(
        name="Level 1: First Wave",
        graph=g,
        source=g.nodes["You"],
        dest=g.nodes["HQ"],
        num_packets=20,
        ack_timeout=30,
        crash_chance=0.03,
    )
