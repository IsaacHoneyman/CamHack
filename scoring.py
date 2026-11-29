"""Best times, saved on this PC: the fewest ticks for each level, and for a full run.

  - Each level (all but the tutorial) keeps its best (fewest ticks), recorded the moment you win it.
  - The best **full run** is the fewest total ticks for every level played in one go from
    the title's Play (no skipped levels; replaying a level during the run keeps your best
    try at it). It's the big number on the title screen.

Saved in `highscore.json` next to the game (git-ignored, so every machine has its own).
Stars come from the level's par: at or under par = 3, within 1.5x par = 2, else 1. The
tutorial has no par and isn't timed. Old points-format files are ignored.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

HIGHSCORE_FILE = Path(__file__).resolve().parent / "highscore.json"

# Best times are saved under each level's fixed `Level.key`; files from before that used
# the level's name, so those names are converted on load (nobody loses their times).
OLD_NAMES = {
    "Level 1: First Wave": "park", "Level 2: Second Surge": "beach", "Level 3: Twin Harbours": "port",
    "Level 4: Three Harbours": "flood", "Level 5: Storm Front": "blizzard",
}


def course() -> str:
    """The scored levels in play order (their keys), e.g. "park,beach,green,...". A best full
    run is saved with it and only counts while the levels stay the same."""
    from levels import LEVELS  # here, not at the top: levels doesn't need scoring
    return ",".join(lvl.key for lvl in (make() for make in LEVELS) if not lvl.tutorial)


def stars_for(ticks: int, par: int) -> int:
    """3 stars at or under par, 2 within 1.5x par, else 1."""
    if ticks <= par:
        return 3
    if ticks <= par * 1.5:
        return 2
    return 1


class Records:
    """The best times on this PC: `levels` (Level.key -> {"ticks", "date"}) and `run`
    (the best full run's {"ticks", "date", "course"}, or None)."""

    def __init__(self) -> None:
        self.levels: dict[str, dict] = {}
        self.run: dict | None = None
        try:
            data = json.loads(HIGHSCORE_FILE.read_text())
            if isinstance(data, dict):
                for name, r in data.get("levels", {}).items():
                    key = OLD_NAMES.get(str(name), str(name))
                    rec = self._rec(r)
                    if key not in self.levels or rec["ticks"] < self.levels[key]["ticks"]:
                        self.levels[key] = rec
                run = data.get("run")
                # A full run only counts for the course it was played on: adding a level
                # makes a run longer, so an older run (or one from before this was kept) is dropped.
                if run and run.get("course") == course():
                    self.run = {**self._rec(run), "course": course()}
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            self.levels, self.run = {}, None

    @staticmethod
    def _rec(r: dict) -> dict:
        return {"ticks": int(r["ticks"]), "date": str(r.get("date", ""))}

    def record_level(self, level_key: str, ticks: int) -> bool:
        """A win of the level with `level_key` in `ticks`: True (and saved) if it's a new best."""
        old = self.levels.get(level_key)
        if old is not None and old["ticks"] <= ticks:
            return False
        self.levels[level_key] = {"ticks": int(ticks), "date": date.today().isoformat()}
        self.save()
        return True

    def record_run(self, ticks: int) -> bool:
        """A full run of every level in `ticks` in total: True (and saved) if it's a new best."""
        if self.run is not None and self.run["ticks"] <= ticks:
            return False
        self.run = {"ticks": int(ticks), "date": date.today().isoformat(), "course": course()}
        self.save()
        return True

    def save(self) -> None:
        try:
            HIGHSCORE_FILE.write_text(json.dumps({"run": self.run, "levels": self.levels}, indent=1))
        except OSError:
            pass  # read-only folder: keep them for this session only
