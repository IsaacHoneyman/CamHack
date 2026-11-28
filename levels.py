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
    par_ticks: int = 60    # finish within this for 3 stars (x1.5 for 2 stars)
    tagline: str = ""      # one-liner shown on the level card
    # success chance of 1st, 2nd, 3rd, 4th+ reboot attempt (placeholder values)
    reboot_chances: tuple[float, ...] = (0.5, 0.75, 0.9, 1.0)
    cat_stay: tuple[int, int] = (2, 3)  # ticks a cat hunts on a line
    cat_appetite: int = 1               # pigeons a cat snatches per tick

    def new_simulation(self) -> Simulation:
        return Simulation(self.graph, self.source, self.dest, self.num_packets,
                          ack_timeout=self.ack_timeout, crash_chance=self.crash_chance,
                          reboot_chances=self.reboot_chances,
                          cat_stay=self.cat_stay, cat_appetite=self.cat_appetite)


def _build(people: dict, links: list) -> Graph:
    """people: name -> (packets per tick, x, y). links: (a, b, packets per tick, cat chance)."""
    g = Graph()
    for name, (rate, x, y) in people.items():
        g.add_node(name, rate, x, y)
    for a, b, cap, cat in links:
        g.connect(a, b, cap, cat)
    return g


def level_one() -> Level:
    g = _build(
        {
            "You":  (3.0, 80, 390),
            "Ana":  (2.0, 330, 220),
            "Ben":  (1.5, 330, 560),
            "Cleo": (1.0, 600, 300),
            "Dev":  (2.0, 600, 520),
            "HQ":   (3.0, 880, 390),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 2, 0.03),
            ("Ana", "Ben", 1, 0.04),
            ("Ana", "Cleo", 2, 0.04),
            ("Ben", "Dev", 2, 0.04),
            ("Cleo", "Dev", 1, 0.05),
            ("Cleo", "HQ", 2, 0.03),
            ("Dev", "HQ", 2, 0.03),
        ],
    )
    return Level(
        name="Level 1: First Wave",
        tagline="The water's rising. Get 8 messages to HQ and hear back.",
        graph=g, source=g.nodes["You"], dest=g.nodes["HQ"],
        num_packets=8, ack_timeout=16, crash_chance=0.01, par_ticks=28,
    )


def level_two() -> Level:
    g = _build(
        {
            "You":  (3.0, 80, 390),
            "Ana":  (2.0, 250, 200),
            "Ben":  (3.0, 250, 390),
            "Cleo": (1.0, 250, 580),
            "Dev":  (2.0, 470, 150),
            "Eli":  (2.0, 470, 390),
            "Fay":  (3.0, 470, 610),
            "Gus":  (2.0, 690, 260),
            "Hana": (2.5, 690, 520),
            "HQ":   (3.0, 900, 390),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 3, 0.02),
            ("You", "Cleo", 2, 0.03),
            ("Ana", "Ben", 1, 0.05),
            ("Ben", "Cleo", 1, 0.05),
            ("Ana", "Dev", 2, 0.07),
            ("Ben", "Eli", 2, 0.03),
            ("Cleo", "Fay", 3, 0.03),
            ("Dev", "Eli", 1, 0.05),
            ("Eli", "Fay", 1, 0.05),
            ("Dev", "Gus", 3, 0.03),
            ("Eli", "Gus", 1, 0.10),
            ("Eli", "Hana", 2, 0.03),
            ("Fay", "Hana", 2, 0.05),
            ("Gus", "HQ", 3, 0.02),
            ("Hana", "HQ", 2, 0.03),
        ],
    )
    return Level(
        name="Level 2: Second Surge",
        tagline="More people, more cats. Split your pigeons across routes.",
        graph=g, source=g.nodes["You"], dest=g.nodes["HQ"],
        num_packets=20, ack_timeout=25, crash_chance=0.012, par_ticks=60,
    )


def level_three() -> Level:
    g = _build(
        {
            "You":  (4.0, 60, 390),
            "Ana":  (2.5, 220, 170),
            "Ben":  (3.0, 220, 390),
            "Cleo": (2.5, 220, 610),
            "Dev":  (1.5, 400, 100),
            "Eli":  (3.0, 400, 300),
            "Fay":  (1.5, 400, 480),
            "Gus":  (2.5, 400, 680),
            "Hana": (3.0, 600, 200),
            "Ivy":  (1.5, 600, 400),
            "Jay":  (3.0, 600, 600),
            "Kim":  (2.5, 780, 290),
            "Lou":  (2.5, 780, 500),
            "HQ":   (4.0, 940, 390),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 3, 0.03),
            ("You", "Cleo", 2, 0.03),
            ("Ana", "Ben", 1, 0.06),
            ("Ben", "Cleo", 1, 0.06),
            ("Ana", "Dev", 2, 0.05),
            ("Ana", "Eli", 1, 0.06),
            ("Ben", "Eli", 2, 0.04),
            ("Ben", "Fay", 2, 0.04),
            ("Cleo", "Fay", 1, 0.06),
            ("Cleo", "Gus", 2, 0.05),
            ("Dev", "Hana", 2, 0.05),
            ("Eli", "Hana", 1, 0.06),
            ("Eli", "Ivy", 2, 0.04),
            ("Fay", "Ivy", 1, 0.06),
            ("Fay", "Jay", 2, 0.04),
            ("Gus", "Jay", 2, 0.05),
            ("Hana", "Kim", 2, 0.04),
            ("Ivy", "Kim", 1, 0.06),
            ("Ivy", "Lou", 2, 0.04),
            ("Jay", "Lou", 2, 0.04),
            ("Kim", "HQ", 3, 0.03),
            ("Lou", "HQ", 3, 0.03),
        ],
    )
    return Level(
        name="Level 3: Storm Front",
        tagline="Bigger coast, hungrier cats, flakier people. Trust nobody.",
        graph=g, source=g.nodes["You"], dest=g.nodes["HQ"],
        num_packets=24, ack_timeout=30, crash_chance=0.01, par_ticks=85,
    )


LEVELS = [level_one, level_two, level_three]
