"""Pigeon School: the tutorial level's lesson script.

One lesson at a time, each waiting for the player to actually do the thing. The
tutorial level has no random cats or crashes; the script places its one cat and
one crash itself (`Simulation.place_cat` / `Simulation.crash`) when the lesson
needs them, so it plays out the same way every time.

The UI owns drawing and input; it asks this object for the current lesson, what
to highlight, and tells it when Next is pressed. Lessons read the UI's state
(routes drawn, reboot mode...) duck-typed, so there's no import of game.ui here.
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Lesson:
    key: str
    title: str
    text: str
    needs_next: bool = False  # an info card: finished by pressing Next (or Enter)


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
           "Press Space (or the Send button) to launch a batch of pigeons down your route. "
           "Each Send launches up to {per_send} per route."),
    Lesson("step", "Step time forward",
           "The game is turn-based: press Enter (or Step) to move one tick. Pigeons hop one line "
           "per tick, and each person finishes their whole batch before passing anything on "
           "(watch their thought bubbles). Step until a pigeon reaches {hq}."),
    Lesson("ack", "Wait for the ACK",
           "A message reached {hq}! It only counts once its green ACK pigeon lands back home. "
           "Keep stepping until the first ACK arrives."),
    Lesson("cat", "A cat!",
           "Cats sit on a line and snatch a pigeon every tick they're there. Drag your route's "
           "thick line (grab it anywhere along it) onto another person to bend it around the cat. "
           "The thin arrowed line beside it is where the ACKs fly home."),
    Lesson("halt", "This cat won't stay long",
           "Another cat, on {halt_from} > {halt_to}, but it only hunts for 2 more ticks (count its "
           "paw dots): not worth a detour. Press H (or Halt), then click {halt_from}: they hold "
           "their pigeons for one step instead of flying them into the cat. Then Step until the cat leaves."),
    Lesson("resend", "Resend lost pigeons",
           "Lost pigeons are never announced: you only notice a missing ACK. Once every pigeon "
           "is out, Send resends the oldest ones still waiting for an ACK. Press Send to resend."),
    Lesson("crash", "{crashed} has crashed!",
           "Crashed people look like they're buffering forever, and pigeons flying into them are "
           "lost. Press R (or Reboot), then click {crashed} to send them a reboot pigeon. "
           "(On real levels nobody tells you who crashed!)"),
    Lesson("finish", "Bring them all home",
           "That's every mechanic! Keep sending and stepping until all {total} ACKs are home. "
           "Tip: you can have {routes} routes here, so draw a second one to send down both at once."),
]

CAT_HOLD_TICKS = 3  # the lesson's cat keeps at least this many ticks left until you dodge it
HALT_CAT_TICKS = 2  # the halt lesson's cat: two more hunting ticks, held there until you halt


class Tutorial:
    def __init__(self, ui) -> None:
        self.ui = ui
        self.index = 0
        self.finished = False
        self.completed_at = -99.0   # ui.elapsed when the last lesson was completed ("Nice!")
        self.cat_edge = None        # the scripted cat's line
        self.crashed = None         # the scripted crash's person
        self.halt_cat = None        # the halt lesson's cat line...
        self.halt_from = None       # ...and the person sending into it
        self.halted_once = False    # the player halted them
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
        level = self.ui.level
        return text.format(
            hq=level.dest.name,
            crashed=self.crashed.name if self.crashed is not None else "Someone",
            total=level.num_packets,
            halt_from=self.halt_from.name if self.halt_from is not None else "them",
            halt_to=self.halt_cat.other(self.halt_from).name if self.halt_cat is not None else "",
            routes=level.route_limit,
            per_send=min(5, level.num_packets),
        )

    @property
    def title(self) -> str:
        return self._fmt(self.lesson.title)

    @property
    def text(self) -> str:
        return self._fmt(self.lesson.text)

    def highlights(self) -> list[tuple]:
        """What to point at: ("node", n), ("button", key) or ("cat", edge)."""
        if self.finished:
            return []
        ui, key = self.ui, self.lesson.key
        if key in ("route", "way_back"):
            return [("node", ui.level.dest)]
        if key == "send":
            return [("button", "send")]
        if key in ("step", "ack"):
            return [("button", "step")]
        if key == "cat" and self.cat_edge is not None:
            return [("cat", self.cat_edge)]
        if key == "halt" and self.halt_cat is not None:
            if self.halted_once:
                return [("button", "step")]
            return [("cat", self.halt_cat), ("node", self.halt_from) if ui.halt_mode else ("button", "halt")]
        if key == "resend":
            return [("button", "send")]
        if key == "crash" and self.crashed is not None:
            if self.crashed.reboot_pending:  # reboot pigeon sent: now step until it lands
                return [("button", "step")]
            return [("node", self.crashed)] if ui.reboot_mode else [("button", "reboot")]
        return []

    # ---- input: the tutorial only lets you do what the current lesson asks

    def blocked(self, action: str, node=None) -> str | None:
        """Why the player can't do `action` right now, or None to let it through.

        Actions: "draw" (click `node` to draw a route), "send", "step", "drag" (grab a
        route's line), "delete", "undo" (Backspace / cancel drawing), "halt_mode",
        "halt" (`node`), "reboot_mode", "reboot" (`node`). Everything is allowed once
        the last lesson (free play) starts."""
        if self.finished:
            return None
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
        if key == "cat":
            return None if action == "drag" else \
                "Drag your route's thick line onto another person to go round the cat."
        if key == "halt" and self.halt_from is not None:
            who = self.halt_from.name
            if self.halted_once:
                return None if action == "step" else "Now Step (Enter) until the cat leaves."
            if action == "halt_mode" or (action == "halt" and node is self.halt_from):
                return None
            if action == "halt":
                return f"Halt {who}: they're the one sending pigeons into the cat."
            return f"Press H (or Halt), then click {who}."
        if key == "crash" and self.crashed is not None:
            who = self.crashed.name
            if self.crashed.reboot_pending:
                return None if action == "step" else "Now Step (Enter) until the reboot pigeon lands."
            if action == "reboot_mode" or (action == "reboot" and node is self.crashed):
                return None
            if action == "reboot":
                return f"It's {who} who crashed: reboot them."
            return f"Press R (or Reboot), then click {who}."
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
        """Called every frame: complete lessons whose goal is met (several in a row if
        the player got ahead of the script), and keep the lesson's cat in place."""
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
            return any(s.times_sent for s in sim.packets.values())
        if key == "step":
            return bool(sim.delivered)
        if key == "ack":
            return bool(sim.acked)
        if key == "cat":
            return bool(ui.plans) and not any(self.cat_edge in self._plan_edges(p) for p in ui.plans)
        if key == "halt":
            return self.halt_cat is None or (self.halted_once and not self.halt_cat.has_cat)
        if key == "resend":  # nothing left to resend also counts
            return any(s.times_sent >= 2 for s in sim.packets.values()) or sim.won
        if key == "crash":
            return self.crashed is None or not self.crashed.is_down
        if key == "finish":
            return sim.won
        return True

    def _advance(self) -> None:
        if self.lesson.key == "cat" and self.cat_edge is not None:
            self.cat_edge.cat_ticks = 1  # dodged: the cat wanders off after the next tick
        self.index += 1
        self.completed_at = self.ui.elapsed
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
        if key == "cat":
            self.cat_edge = self._pick_cat_edge()
            sim.place_cat(self.cat_edge, CAT_HOLD_TICKS + 1)
            ui.scripted_cat(self.cat_edge)
        elif key == "halt":
            self.halt_from, self.halt_cat = self._pick_halt_spot()
            sim.place_cat(self.halt_cat, HALT_CAT_TICKS)
            ui.scripted_cat(self.halt_cat)
        elif key == "crash":
            self.crashed = self._pick_crash()
            sim.crash(self.crashed)
            ui.status_message = f"{self.crashed.name} has crashed! Press R, then click them."

    # ---- choosing where the scripted events happen

    @staticmethod
    def _plan_edges(plan) -> set:
        edges = set()
        for path in (plan.nodes, plan.back_nodes):
            for a, b in zip(path, path[1:]):
                edge = a.edge_to(b)
                if edge is not None:
                    edges.add(edge)
        return edges

    def _pick_cat_edge(self):
        """A line in the middle of the player's first route (never touching You or HQ
        if it can help it), so there's an obvious way around."""
        level = self.ui.level
        if self.ui.plans:
            path = self.ui.plans[0].nodes
            hops = list(zip(path, path[1:]))
            inner = [(a, b) for a, b in hops if a is not level.source and b not in level.dests]
            a, b = (inner or hops)[len(inner or hops) // 2]
            return a.edge_to(b)
        nodes = level.graph.nodes
        return nodes["Ana"].edge_to(nodes["Cleo"])

    def _pick_halt_spot(self):
        """(person, line) for the halt lesson: a hop on the player's first route, from
        someone holding pigeons if possible, and not the earlier cat's line."""
        level = self.ui.level
        path = self.ui.plans[0].nodes if self.ui.plans else [level.source, level.graph.nodes["Ana"]]
        hops = [(a, b) for a, b in zip(path, path[1:]) if a.edge_to(b) is not self.cat_edge]
        hops = hops or list(zip(path, path[1:]))
        busy = [(a, b) for a, b in hops if a.current_packets]
        relay = [(a, b) for a, b in hops if a is not level.source]
        a, b = (busy or relay or hops)[0]
        return a, a.edge_to(b)

    def _pick_crash(self):
        """The last helper on the player's first route (nearest HQ)."""
        level = self.ui.level
        if self.ui.plans:
            relays = [n for n in self.ui.plans[0].nodes if n is not level.source and n not in level.dests]
            if relays:
                return relays[-1]
        return next(n for n in level.graph.nodes.values()
                    if n is not level.source and n not in level.dests)
