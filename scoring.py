"""Scoring: points for finishing a level, and the all-time high score on disk.

A level's score rewards speed against its par: 1000 * par / ticks (so exactly par = 1000,
twice as fast as par = 2000), plus 500 per star. A run is Levels 1-5 played in order; its
score is the total, and the best run total ever is the all-time high score.
"""
from __future__ import annotations

import json
from datetime import date
from pathlib import Path

HIGHSCORE_FILE = Path(__file__).resolve().parent / "highscore.json"


def stars_for(ticks: int, par: int) -> int:
    """3 stars at or under par, 2 within 1.5x par, else 1."""
    if ticks <= par:
        return 3
    if ticks <= par * 1.5:
        return 2
    return 1


def level_score(ticks: int, par: int) -> int:
    return round(1000 * par / max(1, ticks)) + 500 * stars_for(ticks, par)


def load_high_score() -> dict:
    """{"score": int, "date": "YYYY-MM-DD" or ""}; zero if there's no (readable) file yet."""
    try:
        data = json.loads(HIGHSCORE_FILE.read_text())
        return {"score": int(data.get("score", 0)), "date": str(data.get("date", ""))}
    except (OSError, ValueError, TypeError, AttributeError):
        return {"score": 0, "date": ""}


def save_high_score(score: int) -> dict:
    record = {"score": int(score), "date": date.today().isoformat()}
    try:
        HIGHSCORE_FILE.write_text(json.dumps(record))
    except OSError:
        pass  # read-only folder: keep it for this session only
    return record
