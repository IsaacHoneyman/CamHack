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
    dests: list[Node]      # one or more interchangeable HQs: reaching any of them counts
    num_packets: int
    ack_timeout: int       # ticks before an unacked packet shows as overdue (display only)
    crash_chance: float    # per person per tick
    par_ticks: int | None = 60  # finish within this for 3 stars (x1.5 for 2); None = no par (tutorial).
                                # Set to 1.3x the par bot's median (daily._bot_game, 201 games)
    tagline: str = ""      # one-liner shown on the level card
    cat_stay: tuple[int, int] = (3, 4)  # ticks a cat sits on a line (the first only lets in-flight pigeons by)
    cat_appetite: int = 1               # pigeons a cat snatches per tick
    theme: int = 0         # backdrop: 0 park, 1 beach, 2 rainy town green, 3 container port, 4 sunset town, 5 blizzard, 6 chalkboard, 7 volcano, 8 space, 9 night rooftops, 10 sky islands
    bird: str = "pigeon"   # messenger bird (game/sprites.py BIRD_SPECIES); every level has its own
    cat: str = "ginger"    # cat coat colour (game/sprites.py CAT_COATS); every level has its own
    tutorial: bool = False  # scripted lessons (game/tutorial.py) instead of random events
    key: str = ""          # fixed id best times are saved under (so renaming a level keeps them)
    max_routes: int | None = None  # routes the player may draw; None = route_limit's formula
    routes_per_line: int = 4       # most route lanes on one line (a route's way out and its ACK way back are one each)

    @property
    def dest(self) -> Node:
        """The first HQ (the only one on single-HQ levels)."""
        return self.dests[0]

    @property
    def route_limit(self) -> int:
        """How many routes the player may have at once. Grows with the map: one per four
        people, plus one (6 people -> 2, 10 -> 3, 13-14 -> 4, 16 -> 5)."""
        if self.max_routes is not None:
            return self.max_routes
        return len(self.graph.nodes) // 4 + 1

    def new_simulation(self) -> Simulation:
        return Simulation(self.graph, self.source, self.dests, self.num_packets,
                          ack_timeout=self.ack_timeout, crash_chance=self.crash_chance,
                          cat_stay=self.cat_stay, cat_appetite=self.cat_appetite)


def _build(people: dict, links: list) -> Graph:
    """people: name -> (packets per tick, x, y). links: (a, b, packets per tick, cat chance)."""
    g = Graph()
    for name, (rate, x, y) in people.items():
        g.add_node(name, rate, x, y)
    for a, b, cap, cat in links:
        g.connect(a, b, cap, cat)
    return g


def tutorial() -> Level:
    """Pigeon School: a small map with no random cats or crashes. The tutorial script
    (game/tutorial.py) places its one cat and one crash itself, on cue."""
    g = _build(
        {
            "You":  (3.0, 80, 390),
            "Ana":  (2.0, 330, 230),
            "Ben":  (2.0, 330, 550),
            "Cleo": (2.0, 600, 230),
            "Dev":  (2.0, 600, 550),
            "HQ":   (3.0, 860, 390),
        },
        [
            ("You", "Ana", 2, 0.0),
            ("You", "Ben", 2, 0.0),
            ("Ana", "Ben", 2, 0.0),
            ("Ana", "Cleo", 2, 0.0),
            ("Ben", "Dev", 2, 0.0),
            ("Cleo", "Dev", 2, 0.0),
            ("Cleo", "HQ", 2, 0.0),
            ("Dev", "HQ", 2, 0.0),
        ],
    )
    return Level(
        name="Tutorial: Pigeon School", key="tutorial",
        tagline="Learn the ropes, one step at a time.",
        graph=g, source=g.nodes["You"], dests=[g.nodes["HQ"]],
        num_packets=8, ack_timeout=12, crash_chance=0.0, par_ticks=None, theme=6, bird="pigeon", tutorial=True, cat="ginger",
    )


def park() -> Level:
    # Gentle start: two obvious ways across, rare cats, the odd nap.
    g = _build(
        {
            "You":  (3.0, 80, 390),
            "Ana":  (2.0, 330, 220),
            "Ben":  (2.0, 330, 560),
            "Cleo": (2.0, 600, 260),
            "Dev":  (2.0, 600, 520),
            "HQ":   (3.0, 880, 390),
        },
        [
            ("You", "Ana", 2, 0.02),
            ("You", "Ben", 2, 0.02),
            ("Ana", "Ben", 1, 0.02),
            ("Ana", "Cleo", 2, 0.02),
            ("Ben", "Dev", 2, 0.02),
            ("Cleo", "Dev", 1, 0.02),
            ("Cleo", "HQ", 2, 0.02),
            ("Dev", "HQ", 2, 0.02),
        ],
    )
    return Level(
        name="Level 1: A Walk in the Park", key="park",
        tagline="Get 6 messages to HQ and hear back. Two routes beat one!",
        graph=g, source=g.nodes["You"], dests=[g.nodes["HQ"]],
        num_packets=6, ack_timeout=14, crash_chance=0.01, par_ticks=14,
        bird="robin",
        cat="tabby",
    )


def beach() -> Level:
    # Ben's middle road is fast; Eli-Gus is a cat magnet. First crashes (rare).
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
            ("Ana", "Ben", 1, 0.04),
            ("Ben", "Cleo", 1, 0.04),
            ("Ana", "Dev", 2, 0.05),
            ("Ben", "Eli", 2, 0.03),
            ("Cleo", "Fay", 3, 0.03),
            ("Dev", "Eli", 1, 0.04),
            ("Eli", "Fay", 1, 0.04),
            ("Dev", "Gus", 3, 0.03),
            ("Eli", "Gus", 1, 0.09),
            ("Eli", "Hana", 2, 0.03),
            ("Fay", "Hana", 2, 0.04),
            ("Gus", "HQ", 3, 0.02),
            ("Hana", "HQ", 2, 0.03),
        ],
    )
    return Level(
        name="Level 2: Seagull Shore", key="beach",
        tagline="More people, more cats. Split your pigeons across routes.",
        graph=g, source=g.nodes["You"], dests=[g.nodes["HQ"]],
        num_packets=14, ack_timeout=22, crash_chance=0.009, par_ticks=39,
        theme=1, bird="seagull", cat="cream",
    )


def green() -> Level:
    # A thunderstorm over the town green: one HQ like level 2, but a bigger map with more
    # cats. Ivy's middle road into HQ is wide but cat-prone, Fay is slow, and the flanks
    # (Ana-Dev-Hana, Cleo-Gus-Jay) are long but steady. Sits between levels 2 and 4.
    g = _build(
        {
            "You":  (3.0, 70, 390),
            "Ana":  (2.5, 240, 190),
            "Ben":  (2.0, 240, 390),
            "Cleo": (2.5, 240, 590),
            "Dev":  (2.0, 450, 110),
            "Eli":  (3.0, 450, 300),
            "Fay":  (1.5, 450, 480),
            "Gus":  (2.0, 450, 670),
            "Hana": (2.5, 680, 200),
            "Ivy":  (2.0, 680, 390),
            "Jay":  (2.5, 680, 580),
            "HQ":   (3.0, 900, 390),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 3, 0.03),
            ("You", "Cleo", 2, 0.03),
            ("Ana", "Ben", 1, 0.05),
            ("Ben", "Cleo", 1, 0.05),
            ("Ana", "Dev", 2, 0.03),
            ("Ana", "Eli", 2, 0.04),
            ("Ben", "Eli", 2, 0.04),
            ("Ben", "Fay", 2, 0.04),
            ("Cleo", "Fay", 2, 0.04),
            ("Cleo", "Gus", 2, 0.03),
            ("Dev", "Eli", 1, 0.05),
            ("Fay", "Gus", 1, 0.05),
            ("Dev", "Hana", 2, 0.04),
            ("Eli", "Hana", 2, 0.04),
            ("Eli", "Ivy", 2, 0.05),
            ("Fay", "Ivy", 2, 0.05),
            ("Fay", "Jay", 2, 0.04),
            ("Gus", "Jay", 2, 0.04),
            ("Hana", "HQ", 2, 0.04),
            ("Ivy", "HQ", 3, 0.06),
            ("Jay", "HQ", 2, 0.04),
        ],
    )
    return Level(
        name="Level 3: Thunder Green", key="green",
        tagline="A storm over the town green. Cats are sheltering on the lines: spread out!",
        graph=g, source=g.nodes["You"], dests=[g.nodes["HQ"]],
        num_packets=16, ack_timeout=24, crash_chance=0.011, par_ticks=43,
        theme=2, bird="kingfisher", cat="grey",
    )


def rooftops() -> Level:
    # Midnight Rooftops: the sleepy level. One HQ and gentle cats, but people nod off about twice
    # as often as anywhere else, so it's all about waking them (Awaken) and routing round
    # whoever's asleep. Plenty of rooftop hops (cross-links) so there's always a way round.
    g = _build(
        {
            "You":  (3.0, 70, 390),
            "Ana":  (2.5, 240, 200),
            "Ben":  (2.5, 240, 400),
            "Cleo": (2.5, 240, 600),
            "Dev":  (2.0, 440, 120),
            "Eli":  (2.5, 440, 310),
            "Fay":  (2.5, 440, 490),
            "Gus":  (2.0, 440, 680),
            "Hana": (2.5, 660, 220),
            "Ivy":  (3.0, 660, 400),
            "Jay":  (2.5, 660, 590),
            "HQ":   (3.0, 900, 400),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 3, 0.03),
            ("You", "Cleo", 2, 0.03),
            ("Ana", "Ben", 2, 0.03),
            ("Ben", "Cleo", 2, 0.03),
            ("Ana", "Dev", 2, 0.03),
            ("Ana", "Eli", 2, 0.03),
            ("Ben", "Eli", 2, 0.035),
            ("Ben", "Fay", 2, 0.035),
            ("Cleo", "Fay", 2, 0.03),
            ("Cleo", "Gus", 2, 0.03),
            ("Dev", "Eli", 1, 0.04),
            ("Eli", "Fay", 2, 0.035),
            ("Fay", "Gus", 1, 0.04),
            ("Dev", "Hana", 2, 0.03),
            ("Eli", "Hana", 2, 0.035),
            ("Eli", "Ivy", 2, 0.035),
            ("Fay", "Ivy", 2, 0.035),
            ("Fay", "Jay", 2, 0.035),
            ("Gus", "Jay", 2, 0.03),
            ("Hana", "Ivy", 1, 0.04),
            ("Ivy", "Jay", 1, 0.04),
            ("Hana", "HQ", 2, 0.03),
            ("Ivy", "HQ", 3, 0.04),
            ("Jay", "HQ", 2, 0.03),
        ],
    )
    return Level(
        name="Level 4: Midnight Rooftops", key="rooftops",
        tagline="Past midnight, and everyone's nodding off. Wake the sleepers or hop round them!",
        graph=g, source=g.nodes["You"], dests=[g.nodes["HQ"]],
        num_packets=15, ack_timeout=24, crash_chance=0.026, par_ticks=49,
        theme=9, bird="owl", cat="calico",
    )


def blizzard() -> Level:  # Blizzard Pass: one HQ behind a bottleneck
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
        name="Level 7: Blizzard Pass", key="blizzard",
        tagline="Over the pass: one HQ behind a bottleneck, a blizzard, hungry cats and sleepy people.",
        graph=g, source=g.nodes["You"], dests=[g.nodes["HQ"]],
        num_packets=20, ack_timeout=28, crash_chance=0.013, par_ticks=81,
        theme=5, bird="puffin", cat="siamese",
    )


def port() -> Level:
    # Two HQs (either counts). The middle (Ben, Ivy) can reach both but is slow and cat-prone;
    # the flanks are each a clean road to one HQ.
    g = _build(
        {
            "You":      (4.0, 60, 390),
            "Ana":      (2.5, 230, 200),
            "Ben":      (4.0, 230, 390),
            "Cleo":     (2.5, 230, 580),
            "Dev":      (2.0, 430, 120),
            "Eli":      (3.0, 430, 300),
            "Fay":      (3.0, 430, 480),
            "Gus":      (2.0, 430, 660),
            "Hana":     (2.5, 660, 200),
            "Ivy":      (1.5, 660, 390),
            "Jay":      (2.5, 660, 580),
            "North HQ": (3.0, 900, 170),
            "South HQ": (3.0, 900, 610),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 3, 0.05),
            ("You", "Cleo", 2, 0.03),
            ("Ana", "Ben", 1, 0.05),
            ("Ben", "Cleo", 1, 0.05),
            ("Ana", "Dev", 2, 0.03),
            ("Ana", "Eli", 2, 0.04),
            ("Ben", "Eli", 2, 0.04),
            ("Ben", "Fay", 2, 0.04),
            ("Cleo", "Fay", 2, 0.04),
            ("Cleo", "Gus", 2, 0.03),
            ("Eli", "Fay", 1, 0.05),
            ("Dev", "Hana", 2, 0.03),
            ("Eli", "Hana", 2, 0.04),
            ("Eli", "Ivy", 2, 0.05),
            ("Fay", "Ivy", 2, 0.05),
            ("Fay", "Jay", 2, 0.04),
            ("Gus", "Jay", 2, 0.03),
            ("Hana", "North HQ", 3, 0.03),
            ("Ivy", "North HQ", 1, 0.06),
            ("Ivy", "South HQ", 1, 0.06),
            ("Jay", "South HQ", 3, 0.03),
        ],
    )
    return Level(
        name="Level 5: Container Port", key="port",
        tagline="Two HQs now! Either one will do, so spread your pigeons over both.",
        graph=g, source=g.nodes["You"],
        dests=[g.nodes["North HQ"], g.nodes["South HQ"]],
        num_packets=20, ack_timeout=26, crash_chance=0.013, par_ticks=51,
        theme=3, bird="pelican", cat="white",
    )


def flood() -> Level:
    # Three HQs down the far coast; Kim and Lou are shared gateways.
    g = _build(
        {
            "You":      (4.0, 60, 390),
            "Ana":      (3.0, 200, 180),
            "Ben":      (3.0, 200, 390),
            "Cleo":     (3.0, 200, 600),
            "Dev":      (2.0, 370, 100),
            "Eli":      (2.5, 370, 280),
            "Fay":      (2.5, 370, 500),
            "Gus":      (2.0, 370, 680),
            "Hana":     (2.5, 560, 170),
            "Ivy":      (3.0, 560, 390),
            "Jay":      (2.5, 560, 610),
            "Kim":      (2.5, 730, 270),
            "Lou":      (2.5, 730, 510),
            "North HQ": (3.0, 900, 110),
            "Mid HQ":   (3.0, 930, 390),
            "South HQ": (3.0, 900, 670),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 3, 0.03),
            ("You", "Cleo", 2, 0.03),
            ("Ana", "Ben", 1, 0.06),
            ("Ben", "Cleo", 1, 0.06),
            ("Ana", "Dev", 2, 0.04),
            ("Ana", "Eli", 2, 0.05),
            ("Ben", "Eli", 2, 0.04),
            ("Ben", "Fay", 2, 0.04),
            ("Cleo", "Fay", 2, 0.05),
            ("Cleo", "Gus", 2, 0.04),
            ("Dev", "Hana", 2, 0.04),
            ("Eli", "Hana", 1, 0.06),
            ("Eli", "Ivy", 2, 0.05),
            ("Fay", "Ivy", 2, 0.05),
            ("Fay", "Jay", 1, 0.06),
            ("Gus", "Jay", 2, 0.04),
            ("Hana", "North HQ", 2, 0.04),
            ("Hana", "Kim", 2, 0.05),
            ("Ivy", "Kim", 2, 0.05),
            ("Ivy", "Lou", 2, 0.05),
            ("Jay", "Lou", 2, 0.05),
            ("Jay", "South HQ", 2, 0.04),
            ("Kim", "North HQ", 2, 0.04),
            ("Kim", "Mid HQ", 2, 0.04),
            ("Lou", "Mid HQ", 2, 0.04),
            ("Lou", "South HQ", 2, 0.04),
        ],
    )
    return Level(
        name="Level 6: Sunset Flood", key="flood",
        tagline="Three HQs across the flooded town. Any HQ counts: find the clear way in.",
        graph=g, source=g.nodes["You"],
        dests=[g.nodes["North HQ"], g.nodes["Mid HQ"], g.nodes["South HQ"]],
        num_packets=24, ack_timeout=30, crash_chance=0.015, par_ticks=56,
        theme=4, bird="duck", cat="blue",
    )


def volcano() -> Level:
    # Everything at once. Two HQs, each behind a narrow gateway (Oz / Kim up north,
    # Pia / Nia down south), longer trips, thin cross-links, more cats and more naps.
    g = _build(
        {
            "You":      (4.0, 60, 390),
            "Ana":      (2.5, 190, 170),
            "Ben":      (3.0, 190, 390),
            "Cleo":     (2.5, 190, 610),
            "Dev":      (2.5, 340, 100),
            "Eli":      (2.5, 340, 280),
            "Fay":      (2.5, 340, 500),
            "Gus":      (2.5, 340, 680),
            "Hana":     (2.5, 500, 190),
            "Ivy":      (2.5, 500, 390),
            "Jay":      (2.5, 500, 590),
            "Kim":      (2.5, 650, 110),
            "Lou":      (2.5, 650, 300),
            "Max":      (2.5, 650, 480),
            "Nia":      (2.5, 650, 670),
            "Oz":       (3.0, 800, 220),
            "Pia":      (3.0, 800, 560),
            "North HQ": (3.0, 940, 130),
            "South HQ": (3.0, 940, 650),
        },
        [
            ("You", "Ana", 2, 0.04),
            ("You", "Ben", 3, 0.04),
            ("You", "Cleo", 2, 0.04),
            ("Ana", "Ben", 1, 0.07),
            ("Ben", "Cleo", 1, 0.07),
            ("Ana", "Dev", 2, 0.045),
            ("Ana", "Eli", 2, 0.045),
            ("Ben", "Eli", 2, 0.045),
            ("Ben", "Fay", 2, 0.045),
            ("Cleo", "Fay", 2, 0.045),
            ("Cleo", "Gus", 2, 0.045),
            ("Dev", "Eli", 1, 0.07),
            ("Fay", "Gus", 1, 0.07),
            ("Dev", "Hana", 2, 0.045),
            ("Eli", "Hana", 2, 0.06),
            ("Eli", "Ivy", 2, 0.045),
            ("Fay", "Ivy", 2, 0.045),
            ("Fay", "Jay", 2, 0.06),
            ("Gus", "Jay", 2, 0.045),
            ("Hana", "Kim", 2, 0.045),
            ("Hana", "Lou", 2, 0.06),
            ("Ivy", "Lou", 2, 0.045),
            ("Ivy", "Max", 2, 0.045),
            ("Jay", "Max", 2, 0.06),
            ("Jay", "Nia", 2, 0.045),
            ("Kim", "Lou", 1, 0.07),
            ("Max", "Nia", 1, 0.07),
            ("Kim", "Oz", 2, 0.045),
            ("Lou", "Oz", 2, 0.06),
            ("Max", "Pia", 2, 0.06),
            ("Nia", "Pia", 2, 0.045),
            ("Kim", "North HQ", 2, 0.06),
            ("Oz", "North HQ", 3, 0.045),
            ("Pia", "South HQ", 3, 0.045),
            ("Nia", "South HQ", 2, 0.06),
        ],
    )
    return Level(
        name="Level 8: Volcano Ridge", key="volcano",
        tagline="Two HQs behind narrow gateways, and the ground is on fire.",
        graph=g, source=g.nodes["You"],
        dests=[g.nodes["North HQ"], g.nodes["South HQ"]],
        num_packets=21, ack_timeout=34, crash_chance=0.013, par_ticks=90,
        theme=7, bird="crow", cat="black",
    )


def clouds() -> Level:
    # Cloud Kingdom: islands in the sky. The short way across the middle (Ben, Eli/Fay, Ivy) is
    # full of slow, dreamy islanders; round the edges the wind currents are wide and fast but
    # the cats ride them. Two HQs (the Castle up top, the Tower below). Mixing fast and slow
    # routes, and bringing the ACKs home a different way, is the trick.
    g = _build(
        {
            "You":        (4.0, 60, 390),
            "Ana":        (3.0, 190, 170),
            "Ben":        (1.0, 190, 390),
            "Cleo":       (3.0, 190, 610),
            "Dev":        (2.5, 340, 100),
            "Eli":        (1.5, 340, 290),
            "Fay":        (1.5, 340, 490),
            "Gus":        (2.5, 340, 680),
            "Hana":       (3.0, 500, 200),
            "Ivy":        (1.0, 500, 390),
            "Jay":        (3.0, 500, 580),
            "Kim":        (2.5, 650, 110),
            "Lou":        (2.0, 650, 300),
            "Max":        (2.0, 650, 480),
            "Nia":        (2.5, 650, 670),
            "Oz":         (3.0, 800, 230),
            "Pia":        (3.0, 800, 550),
            "Castle HQ":  (3.0, 940, 150),
            "Tower HQ":   (3.0, 940, 630),
        },
        [
            ("You", "Ana", 2, 0.035),
            ("You", "Ben", 3, 0.03),
            ("You", "Cleo", 2, 0.035),
            ("Ana", "Ben", 1, 0.05),
            ("Ben", "Cleo", 1, 0.05),
            ("Ana", "Dev", 3, 0.06),
            ("Ana", "Eli", 2, 0.04),
            ("Ben", "Eli", 2, 0.035),
            ("Ben", "Fay", 2, 0.035),
            ("Cleo", "Fay", 2, 0.04),
            ("Cleo", "Gus", 3, 0.06),
            ("Dev", "Eli", 1, 0.05),
            ("Fay", "Gus", 1, 0.05),
            ("Dev", "Hana", 3, 0.06),
            ("Eli", "Hana", 2, 0.04),
            ("Eli", "Ivy", 2, 0.035),
            ("Fay", "Ivy", 2, 0.035),
            ("Fay", "Jay", 2, 0.04),
            ("Gus", "Jay", 3, 0.06),
            ("Hana", "Kim", 3, 0.06),
            ("Hana", "Lou", 2, 0.04),
            ("Ivy", "Lou", 2, 0.035),
            ("Ivy", "Max", 2, 0.035),
            ("Jay", "Max", 2, 0.04),
            ("Jay", "Nia", 3, 0.06),
            ("Kim", "Lou", 1, 0.05),
            ("Max", "Nia", 1, 0.05),
            ("Kim", "Oz", 2, 0.045),
            ("Lou", "Oz", 2, 0.04),
            ("Max", "Pia", 2, 0.04),
            ("Nia", "Pia", 2, 0.045),
            ("Oz", "Pia", 1, 0.05),
            ("Kim", "Castle HQ", 3, 0.06),
            ("Oz", "Castle HQ", 2, 0.04),
            ("Pia", "Tower HQ", 2, 0.04),
            ("Nia", "Tower HQ", 3, 0.06),
        ],
    )
    return Level(
        name="Level 9: Cloud Kingdom", key="clouds",
        tagline="Up above the storm: dreamy islanders in the middle, fast winds (and cats) round the edge.",
        graph=g, source=g.nodes["You"],
        dests=[g.nodes["Castle HQ"], g.nodes["Tower HQ"]],
        num_packets=22, ack_timeout=36, crash_chance=0.013, par_ticks=96,
        theme=10, bird="swift", cat="tuxedo",
    )


def space() -> Level:
    # The real finale, out in space. A fast "highway" runs down the middle (Ben, Eli/Fay, Ivy,
    # Lou/Max, Pia: wide links) but it's where the cats prowl; the outer lanes are calmer but
    # narrower and slower. Two HQs (Moon and Mars), each reachable from the highway's end.
    g = _build(
        {
            "You":     (4.0, 60, 390),
            "Ana":     (2.5, 190, 170),
            "Ben":     (3.0, 190, 390),
            "Cleo":    (2.5, 190, 610),
            "Dev":     (2.0, 330, 90),
            "Eli":     (3.0, 330, 280),
            "Fay":     (3.0, 330, 500),
            "Gus":     (2.0, 330, 690),
            "Hana":    (2.5, 480, 180),
            "Ivy":     (3.5, 480, 390),
            "Jay":     (2.5, 480, 600),
            "Kim":     (2.0, 630, 90),
            "Lou":     (3.0, 630, 280),
            "Max":     (3.0, 630, 500),
            "Nia":     (2.0, 630, 690),
            "Oz":      (2.5, 780, 180),
            "Pia":     (3.5, 780, 390),
            "Quin":    (2.5, 780, 600),
            "Moon HQ": (3.0, 940, 230),
            "Mars HQ": (3.0, 940, 550),
        },
        [
            ("You", "Ana", 2, 0.03),
            ("You", "Ben", 3, 0.035),
            ("You", "Cleo", 2, 0.03),
            ("Ana", "Ben", 1, 0.05),
            ("Ben", "Cleo", 1, 0.05),
            ("Ana", "Dev", 2, 0.03),
            ("Ana", "Eli", 2, 0.035),
            ("Ben", "Eli", 2, 0.035),
            ("Ben", "Fay", 2, 0.035),
            ("Cleo", "Fay", 2, 0.035),
            ("Cleo", "Gus", 2, 0.03),
            ("Dev", "Hana", 2, 0.035),
            ("Eli", "Hana", 1, 0.04),
            ("Eli", "Ivy", 3, 0.05),
            ("Fay", "Ivy", 3, 0.05),
            ("Fay", "Jay", 1, 0.04),
            ("Gus", "Jay", 2, 0.035),
            ("Hana", "Kim", 2, 0.035),
            ("Hana", "Lou", 2, 0.035),
            ("Ivy", "Lou", 3, 0.05),
            ("Ivy", "Max", 3, 0.05),
            ("Jay", "Max", 2, 0.035),
            ("Jay", "Nia", 2, 0.035),
            ("Kim", "Oz", 2, 0.035),
            ("Lou", "Oz", 1, 0.04),
            ("Lou", "Pia", 3, 0.05),
            ("Max", "Pia", 3, 0.05),
            ("Max", "Quin", 1, 0.04),
            ("Nia", "Quin", 2, 0.035),
            ("Oz", "Moon HQ", 2, 0.035),
            ("Pia", "Moon HQ", 2, 0.05),
            ("Pia", "Mars HQ", 2, 0.05),
            ("Quin", "Mars HQ", 2, 0.035),
        ],
    )
    return Level(
        name="Level 10: Comet Causeway", key="space",
        tagline="Out among the stars: the fast highway is cat country. Moon or Mars, either HQ will do.",
        graph=g, source=g.nodes["You"],
        dests=[g.nodes["Moon HQ"], g.nodes["Mars HQ"]],
        num_packets=20, ack_timeout=36, crash_chance=0.013, par_ticks=110,
        theme=8, bird="astro", cat="cosmic",
    )


LEVELS = [tutorial, park, beach, green, rooftops, port, flood, blizzard, volcano, clouds, space]
