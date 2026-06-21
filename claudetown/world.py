"""Loading and saving the town's structured state.

All persistent state lives as JSON under state/ so a future browser or Godot
front-end can render the town without touching the engine:

    state/town.json        - town, locations, civic & physical systems
    state/characters.json  - the cast, including each one's memory stream

logs/day-NNN.md holds the human-readable story of each day.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "state"
LOGS_DIR = ROOT / "logs"
TOWN_FILE = STATE_DIR / "town.json"
CHARACTERS_FILE = STATE_DIR / "characters.json"


def founded() -> bool:
    return TOWN_FILE.exists() and CHARACTERS_FILE.exists()


def _read(path: Path) -> dict:
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def _write(path: Path, data) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(data, f, indent=2, ensure_ascii=False)
        f.write("\n")
    os.replace(tmp, path)


def load_town() -> dict:
    return _read(TOWN_FILE)


def load_characters() -> list[dict]:
    return _read(CHARACTERS_FILE)["characters"]


def save_town(town: dict) -> None:
    _write(TOWN_FILE, town)


def save_characters(characters: list[dict]) -> None:
    _write(CHARACTERS_FILE, {"characters": characters})


def log_path(day: int) -> Path:
    return LOGS_DIR / f"day-{day:03d}.md"


def write_log(day: int, text: str) -> Path:
    path = log_path(day)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def clamp(value, lo, hi):
    return max(lo, min(hi, value))
