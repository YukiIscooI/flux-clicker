import copy
import json
import os
import sys
from pathlib import Path


def config_dir():
    if sys.platform == "win32":
        base = Path(os.environ.get("APPDATA") or Path.home())
    else:
        base = Path(os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config")
    path = base / "flux-clicker"
    path.mkdir(parents=True, exist_ok=True)
    return path


DEFAULTS = {
    "clicker": {"cps": 15.0, "button": "left", "click_type": "single",
                "jitter": 8, "hold_ms": 12, "limit": 0},
    "bindings": {"toggle": "key:f6", "hold": "mouse:x2", "stop": "key:f8"},
    "block_triggers": sys.platform == "win32",
    "accent": "Graphite",
    "reduced_motion": False,
    "hud": True,
    "always_on_top": False,
    "stats": {"total": 0},
    "macros": [
        {"id": "doubletap", "name": "Double tap", "trigger": "mouse:x1", "mode": "once",
         "repeat": 1, "steps": [
             {"type": "tap", "input": "mouse:left"},
             {"type": "wait", "ms": 45},
             {"type": "tap", "input": "mouse:left"},
         ]},
    ],
}


def _merge(base, extra):
    for key, value in extra.items():
        if isinstance(value, dict) and isinstance(base.get(key), dict):
            _merge(base[key], value)
        else:
            base[key] = value
    return base


class Config:
    def __init__(self, path=None):
        self.path = Path(path) if path else config_dir() / "config.json"
        self.data = copy.deepcopy(DEFAULTS)
        try:
            with open(self.path, encoding="utf-8") as fh:
                _merge(self.data, json.load(fh))
        except (OSError, ValueError):
            pass

    def save(self):
        tmp = self.path.with_suffix(".tmp")
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump(self.data, fh, indent=2)
        os.replace(tmp, self.path)

    def reset(self):
        total = self.data["stats"]["total"]
        fresh = copy.deepcopy(DEFAULTS)
        self.data.clear()
        self.data.update(fresh)
        self.data["stats"]["total"] = total
