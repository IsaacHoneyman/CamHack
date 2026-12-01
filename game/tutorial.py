"""Pigeon School: the tutorial level's lesson script.

One lesson at a time, each waiting for the player to actually do the thing, and each
staged so the action makes sense right then: the cat lands just as pigeons are about
to fly into it (reroute to save them), the short-stay cat lands just as your new batch
is about to leave (halt to save them), someone falls asleep just ahead of your pigeons
(so some really are lost, and resending means something).

It is fully deterministic: the map has no random cats or crashes, the script places
its cats and its sleeper itself, every player move is forced (the tutorial is strict:
`blocked`), and the random generator is seeded. So it plays out the same every time.

The UI owns drawing and input; it asks this object for the current lesson, what to
highlight and whether an action is allowed, and tells it when Next is pressed. Lessons
read the UI's state duck-typed, so there's no import of game.ui here.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Lesson:
    key: str
    title: str
    text: str
    needs_next: bool = False  # an info card: finished by pressing Next (or Enter)
    after: str = ""           # once done: what to watch now; the player Steps one tick before the next lesson


COUNT_TARGET = 3    # the pigeon-count lesson: set the route to send this many
CAT_HOLD_TICKS = 3  # the reroute lesson's cat keeps at least this many ticks left until you dodge it
HALT_CAT_TICKS = 2  # the halt lesson's cat: lands, then hunts one tick; held there until you halt
STEP_TICKS = 2      # the step lesson: this many ticks, so the pigeons are spread along the route

LESSONS = [
    Lesson("welcome", "Welcome to Pigeon School!",
           "A tsunami took out the internet, so messages now fly by pigeon. You (left) have to "
           "get every message to {hq} (right), and get a receipt back for each one. "
           "Fewer ticks = more stars.", needs_next=True),
    Lesson("route", "Draw a route",
           "Click {hq}. Your route finds the shortest way there through other people. "
           "(On later levels you can click people first to go via them.)"),
    Lesson("way_back", "Choose the way back",
           "Each message that reaches {hq} sends a receipt home: an ACK. Click {hq} again so "
           "the ACKs come back the same way."),
    Lesson("send", "Send pigeons",
           "Press Space (or the Send button) to launch {per_send} pigeons down your route."),
    Lesson("step", "Step time forward",
           "The game is turn-based: press Enter (or Step) to move one tick. Pigeons hop one line "
           "per tick, and each person finishes their whole batch before passing anything on. "
           "Step {step_ticks} times and watch them spread out."),
    Lesson("cat", "A cat! Reroute to save them",
           "A cat just landed on {cat_a} > {cat_b}, and {cat_prey} of your pigeons are flying into "
           "{cat_a} right now: next tick they'd cross the cat and get snatched. Drag the "
           "{cat_a} > {cat_b} line (where the cat is) onto {dodge} to send them round.",
           after="Your pigeons now go round by {dodge}, away from the cat. Step (Enter) to watch."),
    Lesson("ack", "Wait for the ACK",
           "Keep stepping. When a message reaches {hq} it sends a green ACK pigeon home, and the "
           "message only counts once that ACK lands. Step until the first ACK gets home.",
           after="That message is done: its ACK made it home. Step (Enter) to carry on."),
    Lesson("count", "How many pigeons?",
           "Every route sends its own number of pigeons each time you Send ({per_send} so far). "
           "Click your route's thick line to open its card, press - until it says {count_target}, "
           "then press Send. (The Send button adds up all your routes.)"),
    Lesson("halt", "Halt to save them",
           "A cat just landed on {halt_from} > {halt_to}, right where your {count_target} new "
           "pigeons are about to fly! It only stays 2 ticks (count its paw dots), so a detour isn't "
           "worth it. Press H (or Halt), then click {halt_from}: you hold your pigeons for one step "
           "instead of flying them into the cat. Then Step until the cat leaves.",
           after="Your pigeons waited safely and the cat's gone. Step (Enter) to carry on."),
    Lesson("crash", "{crashed} fell asleep!",
           "{crashed} fell asleep. A sleeper keeps what they hold (and any pigeons already flying "
           "to them), but every pigeon sent to them from now on is lost. Press R (or Awaken), then click "
           "{crashed}: a wake-up pigeon flies down your route to wake them.",
           after="{crashed} is awake again, but {lost} pigeon{lost_s} flew in while they slept and "
                 "{lost_was} lost. Step (Enter) to carry on."),
    Lesson("resend", "Resend lost pigeons",
           "Those lost pigeons' ACKs will never come home, and on real levels nobody tells you "
           "which ones were lost. Send always tops up: it resends the oldest pigeons still "
           "missing an ACK. Press Send.",
           after="The resent pigeons are on their way. Step (Enter) to watch them go."),
    Lesson("finish", "Bring them all home",
           "That's every mechanic! Keep sending and stepping until all {total} ACKs are home. "
           "Tip: you can have {routes} routes here, and Send sends each one its own number of "
           "pigeons (0 = it sits out)."),
]


class Tutorial:
    def __init__(self, ui) -> None:
        self.ui = ui
        self.index = 0
        self.finished = False
        self.completed_at = -99.0   # ui.elapsed when the last lesson was completed ("Nice!")
        self.waiting = False        # lesson done, showing its `after` until the player Steps once
        self.wait_tick = 0          # sim tick when the wait began
        self.cat_edge = None        # the reroute lesson's cat line (pigeons cross it from cat_edge_from)...
        self.cat_edge_from = None
        self.dodge_to = None        # ...and who to drag it onto
        self.cat_prey = 0           # pigeons flying into the cat when it landed
        self.halt_cat = None        # the halt lesson's cat line...
        self.halt_from = None       # ...and the person sending into it (You)
        self.halted_once = False    # the player halted them
        self.crashed = None         # the sleeper
        self.lost_at_crash = 0      # sim.lost when they fell asleep
        self.sends_at_start = 0     # pigeons sent so far when the current lesson began
        self._next_pressed = False
        self.nudge_text = ""        # why the last thing the player tried was blocked...
        self.nudged_at = -99.0      # ...and when (ui.elapsed), for the card's shake

    # ---- what the UI shows

    @property
    def lesson(self) -> Lesson:
        return LESSONS[min(self.index, len(LESSONS) - 1)]

    @property
    def number(self) -> tuple[int, int]:
        return min(self.index, len(LESSONS) - 1) + 1, len(LESSONS)

    def _fmt(self, text: str) -> str:
        level, sim = self.ui.level, self.ui.sim
        lost = sim.lost - self.lost_at_crash
        return text.format(
            hq=level.dest.name,
            total=level.num_packets,
            routes=level.route_limit,
            per_send=min(5, level.num_packets),
            step_ticks=STEP_TICKS,
            count_target=COUNT_TARGET,
            cat_a=self.cat_edge_from.name if self.cat_edge is not None else "",
            cat_b=self.cat_edge.other(self.cat_edge_from).name if self.cat_edge is not None else "",
            cat_prey=self.cat_prey,
            dodge=self.dodge_to.name if self.dodge_to is not None else "someone",
            halt_from=self.halt_from.name if self.halt_from is not None else "You",
            halt_to=self.halt_cat.other(self.halt_from).name if self.halt_cat is not None else "",
            crashed=self.crashed.name if self.crashed is not None else "Someone",
            lost=lost, lost_s="" if lost == 1 else "s", lost_was="was" if lost == 1 else "were",
        )

    @property
    def title(self) -> str:
        return "Nice! Now watch it happen" if self.waiting else self._fmt(self.lesson.title)

    @property
    def text(self) -> str:
        return self._fmt(self.lesson.after if self.waiting else self.lesson.text)

    def _total_sent(self) -> int:
        return sum(s.times_sent for s in self.ui.sim.packets.values())

    def highlights(self) -> list[tuple]:
        """What to point at: ("node", n), ("button", key) or ("cat", edge)."""
        if self.finished:
            return []
        ui, key = self.ui, self.lesson.key
        if self.waiting:
            return [("button", "step")]
        if key in ("route", "way_back"):
            return [("node", ui.level.dest)]
        if key in ("send", "resend"):
            return [("button", "send")]
        if key in ("step", "ack"):
            return [("button", "step")]
        if key == "cat" and self.cat_edge is not None:
            return [("cat", self.cat_edge), ("node", self.dodge_to)]
        if key == "count" and ui.plans:
            if ui.plans[0].count == COUNT_TARGET:
                return [("button", "send")]
            return [("button", "route_minus")] if ui.selected_plan is ui.plans[0] else []
        if key == "halt" and self.halt_cat is not None:
            if self.halted_once:
                return [("button", "step")]
            return [("cat", self.halt_cat), ("node", self.halt_from) if ui.halt_mode else ("button", "halt")]
        if key == "crash" and self.crashed is not None:
            if self.crashed.reboot_pending:  # wake-up pigeon sent: now step until it lands
                return [("button", "step")]
            return [("node", self.crashed)] if ui.reboot_mode else [("button", "reboot")]
        return []

    # ---- input: the tutorial only lets you do what the current lesson asks

    def blocked(self, action: str, node=None, edge=None, leg: str | None = None) -> str | None:
        """Why the player can't do `action` right now, or None to let it through.

        Actions: "draw" (click `node` to draw a route), "send", "step", "drag" (grab a
        route's line), "drop" (let go of a dragged line on `node`; `edge` is the line
        that was dragged, `leg` "out"/"back"), "count" (change a route's pigeon count),
        "delete", "undo" (Backspace / cancel drawing), "halt_mode", "halt" (`node`),
        "reboot_mode", "reboot" (`node`). Everything is allowed once the last lesson
        (free play) starts."""
        if self.finished:
            return None
        if self.waiting:
            return None if action == "step" else "Step (Enter) to carry on."
        key, hq = self.lesson.key, self.ui.level.dest.name
        if key == "welcome":
            return "Read this first, then press Next (or Enter)."
        if key == "route":
            if action == "draw" and node is self.ui.level.dest:
                return None
            return f"Click {hq} - the route finds its own way there."
        if key == "way_back":
            if action == "draw" and node is self.ui.level.dest:
                return None
            return f"Click {hq} again, so the ACKs come back the same way."
        if key in ("send", "resend"):
            return None if action == "send" else "Press Space (or Send) to launch your pigeons."
        if key in ("step", "ack"):
            return None if action == "step" else "Press Enter (or Step) to move time on."
        if key == "cat" and self.cat_edge is not None:
            line = f"{self.cat_edge_from.name} > {self.cat_edge.other(self.cat_edge_from).name}"
            if action == "drag":
                return None
            if action == "drop" and node is self.dodge_to and edge is self.cat_edge and leg == "out":
                return None
            return f"Drag the {line} line (the thick one the cat is on) onto {self.dodge_to.name}."
        if key == "count":
            if action in ("drag", "count"):
                return None
            if action == "send":
                if self.ui.plans and self.ui.plans[0].count == COUNT_TARGET:
                    return None
                return f"Set your route to {COUNT_TARGET} first: click its line, then press -."
            if action == "drop":
                return "Just click the line (no need to drag it) to open its card."
            return f"Click your route's line and set it to {COUNT_TARGET} pigeons."
        if key == "halt" and self.halt_from is not None:
            who = self.halt_from.name
            if self.halted_once:
                return None if action == "step" else "Now Step (Enter) until the cat leaves."
            if action == "halt_mode" or (action == "halt" and node is self.halt_from):
                return None
            if action == "halt":
                return f"Halt {who}: that's where your new pigeons are waiting."
            return f"Press H (or Halt), then click {who}."
        if key == "crash" and self.crashed is not None:
            who = self.crashed.name
            if self.crashed.reboot_pending:
                return None if action == "step" else "Now Step (Enter) until the wake-up pigeon lands."
            if action == "reboot_mode" or (action == "reboot" and node is self.crashed):
                return None
            if action == "reboot":
                return f"It's {who} who's asleep: awaken them."
            return f"Press R (or Awaken), then click {who}."
        return None

    def nudge(self, why: str) -> None:
        self.nudge_text = why
        self.nudged_at = self.ui.elapsed

    def next_pressed(self) -> bool:
        """Next button / Enter on an info card. Returns True if it was used."""
        if self.finished or not self.lesson.needs_next:
            return False
        self._next_pressed = True
        self.update()
        return True

    # ---- progress

    def update(self) -> None:
        """Called every frame: complete lessons whose goal is met, pause a tick after
        those with an `after`, and keep the scripted cats in place until dealt with."""
        if self.finished:
            return
        if self.waiting:  # lesson done: the next one starts once the player has stepped a tick
            if self.ui.sim.tick <= self.wait_tick:
                return
            self.waiting = False
            self._advance()
            if self.finished:
                return
        if self.lesson.key == "cat" and self.cat_edge is not None:
            self.cat_edge.cat_ticks = max(self.cat_edge.cat_ticks, CAT_HOLD_TICKS)
        if self.lesson.key == "halt" and self.halt_cat is not None:
            if self.halt_from in self.ui.sim.halted:
                self.halted_once = True
            if not self.halted_once:  # the cat waits for you to halt before counting down
                self.halt_cat.cat_ticks = max(self.halt_cat.cat_ticks, HALT_CAT_TICKS)
        while not self.finished and self._done():
            if self.lesson.after:  # show what happens next for a tick before moving on
                if self.lesson.key == "cat" and self.cat_edge is not None:
                    self.cat_edge.cat_ticks = 1  # dodged: the cat wanders off after the next tick
                self.waiting, self.wait_tick = True, self.ui.sim.tick
                self.completed_at = self.ui.elapsed
                self.ui.sfx.play("save")
                return
            self._advance()

    def _done(self) -> bool:
        ui, sim, key = self.ui, self.ui.sim, self.lesson.key
        if key == "welcome":
            return self._next_pressed
        if key == "route":
            return ui.drawing_back or bool(ui.plans)
        if key == "way_back":
            return bool(ui.plans)
        if key == "send":
            return self._total_sent() > 0
        if key == "step":
            return sim.tick >= STEP_TICKS
        if key == "cat":
            return self.cat_edge is None or not any(self.cat_edge in self._plan_edges(p) for p in ui.plans)
        if key == "ack":
            return bool(sim.acked)
        if key == "count":
            return self._total_sent() > self.sends_at_start
        if key == "halt":
            return self.halt_cat is None or (self.halted_once and not self.halt_cat.has_cat)
        if key == "crash":
            return self.crashed is None or not self.crashed.is_down
        if key == "resend":  # nothing left to resend also counts
            return self._total_sent() > self.sends_at_start or sim.won
        if key == "finish":
            return sim.won
        return True

    def _advance(self) -> None:
        self.index += 1
        self.completed_at = self.ui.elapsed
        self.sends_at_start = self._total_sent()
        self._next_pressed = False
        if self.index >= len(LESSONS):
            self.finished = True
            self.ui.tutorial_finished()
            return
        self.ui.sfx.play("save")
        self._enter()

    def _enter(self) -> None:
        """Scripted events for the lesson that just started."""
        ui, sim, key = self.ui, self.ui.sim, self.lesson.key
        route = ui.plans[0].nodes if ui.plans else None
        if key == "cat" and route:
            self._land_reroute_cat(route)
        elif key == "halt" and route:
            # The new batch is waiting at You: a short-stay cat lands right in its way
            self.halt_from, self.halt_cat = route[0], route[0].edge_to(route[1])
            sim.place_cat(self.halt_cat, HALT_CAT_TICKS)
            ui.scripted_cat(self.halt_cat)
        elif key == "crash" and route:
            self.crashed = self._pick_sleeper(route)
            self.lost_at_crash = sim.lost
            sim.crash(self.crashed)
            ui.status_message = f"{self.crashed.name} fell asleep! Press R, then click them."

    # ---- staging the scripted events

    @staticmethod
    def _plan_edges(plan) -> set:
        edges = set()
        for path in (plan.nodes, plan.back_nodes):
            for a, b in zip(path, path[1:]):
                edge = a.edge_to(b)
                if edge is not None:
                    edges.add(edge)
        return edges

    @staticmethod
    def _incoming(node, sender) -> int:
        """Pigeons flying sender -> node right now."""
        edge = node.edge_to(sender)
        return 0 if edge is None else sum(1 for _, dest in edge.in_transit if dest is node)

    def _land_reroute_cat(self, route) -> None:
        """A cat on a line of the route that pigeons are about to cross (they're flying into
        its near end now), and that can be swapped for a detour through one person."""
        level, sim = self.ui.level, self.ui.sim
        best = None
        for i in range(1, len(route) - 1):
            a, b = route[i], route[i + 1]
            detour = [n for n in a.neighbours() if n not in route and b in n.neighbours()
                      and n not in level.dests]
            if not detour:
                continue
            prey = self._incoming(a, route[i - 1])
            if best is None or prey > best[0]:
                best = (prey, a, b, detour[0])
        if best is None:  # no swappable line: any line will do
            a, b = route[-2], route[-1]
            best = (0, a, b, next(iter(n for n in a.neighbours() if n not in route), route[0]))
        self.cat_prey, self.cat_edge_from, b, self.dodge_to = best[0], best[1], best[2], best[3]
        self.cat_edge = self.cat_edge_from.edge_to(b)
        sim.place_cat(self.cat_edge, CAT_HOLD_TICKS + 1)
        self.ui.scripted_cat(self.cat_edge)

    def _pick_sleeper(self, route):
        """Someone on the route, at least two people from You, with pigeons flying into
        them now: those land safely, but the next ones sent after them are lost before
        any wake-up pigeon can get there."""
        relays = [(i, n) for i, n in enumerate(route) if 2 <= i < len(route) - 1]
        for i, n in relays:
            if self._incoming(n, route[i - 1]):
                return n
        for i, n in relays:  # pigeons one hop further back
            if i >= 3 and self._incoming(route[i - 1], route[i - 2]):
                return n
        return relays[-1][1] if relays else route[1]
