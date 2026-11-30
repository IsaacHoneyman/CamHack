"""Player settings that last between launches: sound on/off and the volume.

Kept beside the best times (`scoring._save_dir`): `settings.json` next to the game when run
from source (git-ignored), in the player's app-data folder in the downloadable app, and in the
browser's localStorage in the web build. Debug mode is deliberately *not* saved: it's off every
launch. Anything unreadable just falls back to the defaults.
"""
from __future__ import annotations

import json

from scoring import _save_dir, _web_storage

SETTINGS_FILE = _save_dir() / "settings.json"
WEB_STORAGE_KEY = "pigeon-loss-settings"  # localStorage key in the browser build
DEFAULTS = {"muted": False, "volume": 0.8}


def load() -> dict:
    """The saved settings, with defaults for anything missing or broken."""
    out = dict(DEFAULTS)
    try:
        storage = _web_storage()
        text = (storage.getItem(WEB_STORAGE_KEY) if storage is not None else SETTINGS_FILE.read_text()) or "{}"
        data = json.loads(text)
    except Exception:  # no file yet, unreadable, or not JSON
        return out
    if not isinstance(data, dict):
        return out
    if isinstance(data.get("muted"), bool):
        out["muted"] = data["muted"]
    vol = data.get("volume")
    if isinstance(vol, (int, float)) and not isinstance(vol, bool):
        out["volume"] = round(max(0.0, min(1.0, float(vol))), 2)
    return out


def save(muted: bool, volume: float) -> None:
    """Remember the sound settings (quietly does nothing if it can't write)."""
    text = json.dumps({"muted": bool(muted), "volume": round(float(volume), 2)})
    try:
        storage = _web_storage()
        if storage is not None:
            storage.setItem(WEB_STORAGE_KEY, text)
        else:
            SETTINGS_FILE.write_text(text)
    except Exception:
        pass
