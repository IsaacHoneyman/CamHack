"""Daily Flight: a fresh level every day, the same for everyone that day (it's generated
from the date), with its own par and best time. The same generator makes **Random Flight**
practice maps (any number of them, from a random seed; not scored).

The map is laid out like the hand-made levels: You on the left, HQ (or two) on the right,
and three to five columns of people between, each column linked to the next by a
"staircase" of lines that never cross, plus the odd rung up or down a column. One row is
often a fast "highway" that cats love. The backdrop, bird and cat come from one of the
regular levels.

Par is measured the way the regular levels' was: a decent-player bot (`_bot_ticks`) plays
the day's map a few times and par is about 15% over its median. That takes a moment of
pure Python, so `DailyBuilder` does it a slice at a time (`step()` each frame) rather than
freezing the game.
"""
from __future__ import annotations

import random
from datetime import date

from graph import Graph
from levels import Level

def _median(values: list[float]) -> float:
    """statistics.median, written out: the browser build (pygbag) has no `statistics` module and
    would fetch an unrelated PyPI package of that name instead, which hangs the page on load."""
    v = sorted(values)
    mid = len(v) // 2
    return v[mid] if len(v) % 2 else (v[mid - 1] + v[mid]) / 2


NAMES = ["Ana", "Ben", "Cleo", "Dev", "Eli", "Fay", "Gus", "Hana", "Ivy", "Jay", "Kim", "Lou", "Max",
         "Nia", "Oz", "Pia", "Quin", "Rae", "Sam", "Tia"]
# theme -> (bird, cat coat, what to call the place)
THEMES = {0: ("robin", "tabby", "the park"), 1: ("seagull", "cream", "the beach"),
          2: ("kingfisher", "grey", "the town green"), 3: ("pelican", "white", "the port"),
          4: ("duck", "blue", "the flooded town"), 5: ("puffin", "siamese", "the mountain pass"),
          7: ("crow", "black", "the volcano"), 8: ("astro", "cosmic", "the comet road"),
          9: ("owl", "calico", "the rooftops"), 10: ("swift", "tuxedo", "the sky islands")}
BOT_RUNS = 9


def _layout(seed: str) -> dict:
    """A map as plain data (people, links, HQs and the rest of the Level's settings), the
    same every time for the same seed."""
    rng = random.Random(seed)
    cols = rng.choice([3, 4, 4, 5])
    counts = [rng.choice([2, 3, 3])] + [rng.choice([2, 3, 3, 4]) for _ in range(cols - 1)]
    people = {"You": (3.0, 70, 390)}
    names = iter(NAMES)
    grid: list[list[str]] = []
    for c, n in enumerate(counts):
        x = 250 + (720 - 250) * c / (cols - 1)
        col = []
        for r in range(n):
            y = 150 + 480 * (r + 0.5) / n + rng.uniform(-26, 26)
            name = next(names)
            people[name] = (rng.choice([1.5, 2.0, 2.0, 2.5, 2.5, 3.0]), x + rng.uniform(-20, 20), y)
            col.append(name)
        grid.append(col)
    two = rng.random() < 0.35
    hqs = ["North HQ", "South HQ"] if two else ["HQ"]
    for hq, y in zip(hqs, (240, 540) if two else (390,)):
        people[hq] = (3.0, 910, y)

    links: dict[tuple[str, str], tuple[int, float]] = {}

    def link(a: str, b: str, cap: int, cat: float) -> None:
        if (b, a) not in links:
            links[(a, b)] = (cap, round(cat, 3))

    highway = rng.random() < 0.7  # a fast, cat-prone road along the middle row
    mid = {min(col, key=lambda n: abs(people[n][2] - 390)) for col in grid}  # each column's middle-most
    fast_links = 0
    for name in grid[0]:
        link("You", name, rng.choice([2, 2, 3]), rng.uniform(0.02, 0.035))
    for a_col, b_col in zip(grid, grid[1:]):  # a staircase between neighbouring columns: no crossings
        i = j = 0
        pairs = [(a_col[0], b_col[0])]
        while i < len(a_col) - 1 or j < len(b_col) - 1:
            if i == len(a_col) - 1:
                j += 1
            elif j == len(b_col) - 1:
                i += 1
            elif people[a_col[i + 1]][2] - people[b_col[j]][2] < people[b_col[j + 1]][2] - people[a_col[i]][2]:
                i += 1
            else:
                j += 1
            pairs.append((a_col[i], b_col[j]))
        for a, b in pairs:
            if highway and a in mid and b in mid:
                link(a, b, 3, rng.uniform(0.065, 0.085))
                fast_links += 1
            else:
                link(a, b, rng.choice([1, 2, 2, 2, 3]), rng.uniform(0.025, 0.055))
    for col in grid[1:-1]:  # the odd rung up or down a column
        for a, b in zip(col, col[1:]):
            if rng.random() < 0.3:
                link(a, b, 1, rng.uniform(0.04, 0.06))
    last = grid[-1]
    for name in last:  # into the nearest HQ (every HQ gets at least one way in)
        y = people[name][2]
        hq = min(hqs, key=lambda h: abs(people[h][2] - y))
        link(name, hq, rng.choice([2, 3]), rng.uniform(0.025, 0.045))
    for hq in hqs:
        if not any(hq in pair for pair in links):
            near = min(last, key=lambda n: abs(people[n][2] - people[hq][2]))
            link(near, hq, 2, 0.03)
    theme = rng.choice(sorted(THEMES))
    n_people = len(people) - 1 - len(hqs)
    return {
        "people": people, "links": [(a, b, cap, cat) for (a, b), (cap, cat) in links.items()], "hqs": hqs,
        "theme": theme, "highway": fast_links >= 2, "num_packets": min(22, 8 + n_people),
        "crash_chance": round(rng.uniform(0.009, 0.013), 4), "ack_timeout": 10 + 4 * cols,
        "cols": cols,
    }


def _daily_seed(day: date) -> str:
    return f"pigeon-loss-daily-{day.isoformat()}"


def make_level(day: date, par: int | None) -> Level:
    """The day's Level (call again for a fresh copy, like the regular level functions)."""
    return _make(_layout(_daily_seed(day)), f"Daily Flight: {day.strftime('%b')} {day.day}",
                 f"daily-{day.isoformat()}", "Today's map, the same for everyone", par)


def make_random_level(number: int, par: int | None) -> Level:
    """Random Flight map number `number` (a practice map: its key is never saved)."""
    return _make(_layout(f"pigeon-loss-random-{number}"), f"Random Flight: Map {number}",
                 f"random-{number}", "A practice map, made up just now", par)


def _make(plan: dict, name: str, key: str, lead: str, par: int | None) -> Level:
    g = Graph()
    for who, (rate, x, y) in plan["people"].items():
        g.add_node(who, rate, x, y)
    for a, b, cap, cat in plan["links"]:
        g.connect(a, b, cap, cat)
    bird, cat, place = THEMES[plan["theme"]]
    hqs = len(plan["hqs"])
    tagline = (f"{lead}: {plan['num_packets']} messages across {place}"
               + (f", {hqs} HQs" if hqs > 1 else "")
               + (", and a fast road down the middle that cats love." if plan["highway"] else "."))
    return Level(
        name=name, key=key, tagline=tagline, graph=g, source=g.nodes["You"], dests=[g.nodes[h] for h in plan["hqs"]],
        num_packets=plan["num_packets"], ack_timeout=plan["ack_timeout"], crash_chance=plan["crash_chance"],
        par_ticks=par, theme=plan["theme"], bird=bird, cat=cat,
    )


# ---- par: a decent-player bot (the one the regular levels' pars were measured with)

def _simple_paths(src, dests, max_hops: int) -> list:
    out = []

    def go(node, path, seen):
        if node in dests:
            out.append(list(path))
            return
        if len(path) > max_hops or len(out) > 4000:
            return
        for e in node.edges:
            nxt = e.other(node)
            if nxt not in seen:
                seen.add(nxt)
                path.append(nxt)
                go(nxt, path, seen)
                path.pop()
                seen.discard(nxt)

    go(src, [src], {src})
    return out


def _path_cost(p, load) -> float:
    t = 0.0
    for a, b in zip(p, p[1:]):
        e = a.edge_to(b)
        t += 1 + 2.0 / e.capacity + e.fail_chance * 25 + load.get(e, 0) * 3
    for n in p[1:-1]:
        t += 2.0 / n.process_rate
    return t


def _choose_routes(level, paths) -> list:
    lanes, chosen, load = {}, [], {}
    for _ in range(level.route_limit):
        best = None
        for p in paths:
            if p in chosen:
                continue
            edges = [a.edge_to(b) for a, b in zip(p, p[1:])]
            if any(lanes.get(e, 0) + 2 > level.routes_per_line for e in edges):
                continue
            c = _path_cost(p, load)
            if best is None or c < best[0]:
                best = (c, p, edges)
        if best is None:
            break
        c, p, edges = best
        if chosen and c > _path_cost(chosen[0], {}) * 1.9:
            break
        chosen.append(p)
        for e in edges:
            lanes[e] = lanes.get(e, 0) + 2
            load[e] = load.get(e, 0) + 1
        for n in p[1:-1]:
            for e in n.edges:
                load[e] = load.get(e, 0) + 0.3
    return chosen


def _blocked(route) -> bool:
    for i, (a, b) in enumerate(zip(route, route[1:])):
        if a.edge_to(b).cat_ticks > i:
            return True
    return any(n.is_down for n in route[1:])


def _bot_game(make, seed: int, max_ticks: int = 500):
    """One bot game on the day's map, as a generator that yields every few ticks (so it can
    be spread across frames); its return value is the ticks it took to win (None if it
    didn't). It plays on its own random state, leaving the game's alone between slices."""
    game_state = random.getstate()
    random.seed(seed)
    bot_state = random.getstate()
    random.setstate(game_state)

    def pause():  # swap random states around a yield
        nonlocal bot_state, game_state
        bot_state = random.getstate()
        random.setstate(game_state)
        yield
        game_state = random.getstate()  # (the game may have moved on meanwhile)
        random.setstate(bot_state)

    random.setstate(bot_state)
    try:
        level = make(None)
        sim = level.new_simulation()
        paths = _simple_paths(level.source, set(level.dests), 9)
        yield from pause()
        routes = _choose_routes(level, paths)
        info = []
        for r in routes:
            cap = min(a.edge_to(b).capacity for a, b in zip(r, r[1:]))
            rate = min([n.process_rate for n in r[1:-1]] or [9])
            per = max(1, min(cap, int(rate)))
            info.append({"route": r, "per": per,
                         "rtt": 2 * (len(r) - 1) + sum(2 * per / n.process_rate for n in r[1:-1]) + 2})
        while not sim.won and sim.tick < max_ticks:
            if sim.tick % 6 == 0:
                yield from pause()
            for inf in info:  # wake sleepers on our routes
                r = inf["route"]
                for i, n in enumerate(r[1:-1], 1):
                    if n.is_down and not n.reboot_pending:
                        if not any(m.is_down for m in r[1:i]):
                            sim.reboot(n, r[:i + 1])
                        break
            pending = sim.unacked()
            queue = [n for n in pending if sim.packets[n].times_sent and sim.copies_in_flight(n) == 0]
            queue += [n for n in pending if sim.packets[n].times_sent == 0]
            for inf in sorted(info, key=lambda f: f["rtt"]):
                if not queue:
                    break
                route = inf["route"]
                if _blocked(route):
                    alts = [p for p in paths if not _blocked(p)]
                    alt = min(alts, key=lambda p: _path_cost(p, {}), default=None)
                    if alt is None or _path_cost(alt, {}) > _path_cost(route, {}) * 1.5:
                        continue
                    route = alt
                first = route[1]
                if first not in level.dests and len(first.inbox) + len(first.processing) > inf["per"] * 2:
                    continue
                batch, queue = queue[:inf["per"]], queue[inf["per"]:]
                sim.send(route, batch)
            sim.step()
        return sim.tick if sim.won else None
    finally:
        random.setstate(game_state)


class FlightBuilder:
    """Works out a generated map's par a slice at a time: call `step(budget)` once a frame
    (it stops after about `budget` seconds) until `done`; then `level()` makes the Level.
    `make(par)` builds the map's Level."""

    def __init__(self, make) -> None:
        self.make = make
        self.results: list[int] = []
        self.runs = 0
        self.par: int | None = None
        self._game = None

    @property
    def done(self) -> bool:
        return self.par is not None

    @property
    def progress(self) -> float:
        return 1.0 if self.done else self.runs / BOT_RUNS

    def step(self, budget: float = 0.003) -> None:
        import time
        deadline = time.perf_counter() + budget
        while not self.done and time.perf_counter() < deadline:
            if self._game is None:
                self._game = _bot_game(self.make, 1000 + self.runs)
            try:
                next(self._game)
            except StopIteration as end:
                self._game = None
                self.runs += 1
                if end.value is not None:
                    self.results.append(end.value)
                if self.runs >= BOT_RUNS:
                    med = _median(self.results) if self.results else 150
                    self.par = max(10, int(round(med * 1.15)))

    def finish(self) -> int:
        while not self.done:
            self.step(1.0)
        return self.par

    def level(self) -> Level:
        return self.make(self.finish())


class DailyBuilder(FlightBuilder):
    """Today's Daily Flight (or `day`'s)."""

    def __init__(self, day: date | None = None) -> None:
        self.day = day or date.today()
        super().__init__(lambda par, day=self.day: make_level(day, par))


class RandomBuilder(FlightBuilder):
    """Random Flight map `number` (a fresh random one if not given)."""

    def __init__(self, number: int | None = None) -> None:
        self.number = random.Random().randrange(1000, 100000) if number is None else number
        super().__init__(lambda par, n=self.number: make_random_level(n, par))
