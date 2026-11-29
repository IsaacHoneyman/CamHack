"""Best times, saved on this PC: the fewest ticks for each level.

  - Each level (all but the tutorial) keeps its best (fewest ticks), recorded the moment you win it.
  - The **best total** is those best times added up, from any sessions, once every level has
    one. It's the big number on the title screen.

Saved in `highscore.json` next to the game (git-ignored, so every machine has its own); in the
downloadable app, in the player's app-data folder (see `_save_dir`); in the browser build, in
the browser's localStorage (so they survive reloading the page).
Stars come from the level's par: at or under par = 3, within 1.5x par = 2, else 1. The
tutorial has no par and isn't timed. Old points-format files are ignored.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import date
from pathlib import Path


def _save_dir() -> Path:
    """Where best times live. From source: next to the game (as always). In the downloadable
    app (PyInstaller, `sys.frozen`) the code is unpacked to a temporary folder that's deleted
    on exit, so they go in the player's own app-data folder instead."""
    if not getattr(sys, "frozen", False):
        return Path(__file__).resolve().parent
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home() / "AppData" / "Roaming")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    folder = base / "PigeonLoss"
    try:
        folder.mkdir(parents=True, exist_ok=True)
    except OSError:
        pass
    return folder


HIGHSCORE_FILE = _save_dir() / "highscore.json"
WEB_STORAGE_KEY = "pigeon-loss-best-times"  # localStorage key in the browser build


def _web_storage():
    """The browser's localStorage in the web build (pygbag), else None."""
    if sys.platform != "emscripten":
        return None
    try:
        import platform  # pygbag's platform module exposes the page's `window`
        return platform.window.localStorage
    except Exception:
        return None


def _read_saved() -> str:
    storage = _web_storage()
    if storage is not None:
        return storage.getItem(WEB_STORAGE_KEY) or ""
    return HIGHSCORE_FILE.read_text()


def _write_saved(text: str) -> None:
    storage = _web_storage()
    if storage is not None:
        storage.setItem(WEB_STORAGE_KEY, text)
    else:
        HIGHSCORE_FILE.write_text(text)

# Best times are saved under each level's fixed `Level.key`; files from before that used
# the level's name, so those names are converted on load (nobody loses their times).
OLD_NAMES = {
    "Level 1: First Wave": "park", "Level 2: Second Surge": "beach", "Level 3: Twin Harbours": "port",
    "Level 4: Three Harbours": "flood", "Level 5: Storm Front": "blizzard",
}


def stars_for(ticks: int, par: int) -> int:
    """3 stars at or under par, 2 within 1.5x par, else 1."""
    if ticks <= par:
        return 3
    if ticks <= par * 1.5:
        return 2
    return 1


class Records:
    """The best times on this PC: `levels` (Level.key -> {"ticks", "date"})."""

    def __init__(self) -> None:
        self.levels: dict[str, dict] = {}
        try:
            data = json.loads(_read_saved())
            if isinstance(data, dict):
                for name, r in data.get("levels", {}).items():
                    key = OLD_NAMES.get(str(name), str(name))
                    rec = self._rec(r)
                    if key not in self.levels or rec["ticks"] < self.levels[key]["ticks"]:
                        self.levels[key] = rec
                # (older files also kept a "best full run": there's no such thing now, so it's dropped)
        except (OSError, ValueError, TypeError, AttributeError, KeyError):
            self.levels = {}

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

    def total(self, keys: list[str]) -> int | None:
        """The best times of the levels `keys` added up, or None until every one has a best."""
        if not keys or any(k not in self.levels for k in keys):
            return None
        return sum(self.levels[k]["ticks"] for k in keys)

    def save(self) -> None:
        try:
            _write_saved(json.dumps({"levels": self.levels}, indent=1))
        except Exception:
            pass  # read-only folder / storage blocked: keep them for this session only
