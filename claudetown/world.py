"""Loading, saving, and running the physical/civic systems of Hollowmere.

State lives entirely in JSON under state/ so a future browser or Godot front-end
can render it without touching the engine:

    state/town.json              - locations, resources, systems, council, day
    state/characters/<id>.json   - one file per resident (profile + memory stream)

The systems here are deliberately simple but grounded: water flows from a failing
well into a cistern and is drawn down by people and the farm; food is grown (and
needs water) and eaten; sanitation degrades when water is scarce and pushes up
disease risk, which erodes health. Scarcity in one system spills into the others,
which is where conflict and interesting choices come from.
"""

from __future__ import annotations

import json
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
STATE_DIR = ROOT / "state"
CHAR_DIR = STATE_DIR / "characters"
TOWN_FILE = STATE_DIR / "town.json"
LOG_DIR = ROOT / "logs"


def town_exists() -> bool:
    return TOWN_FILE.exists()


def load_town() -> dict:
    return json.loads(TOWN_FILE.read_text())


def load_characters() -> list[dict]:
    chars = []
    for path in sorted(CHAR_DIR.glob("*.json")):
        chars.append(json.loads(path.read_text()))
    return chars


def save_town(town: dict) -> None:
    STATE_DIR.mkdir(parents=True, exist_ok=True)
    TOWN_FILE.write_text(json.dumps(town, indent=2) + "\n")


def save_character(char: dict) -> None:
    CHAR_DIR.mkdir(parents=True, exist_ok=True)
    (CHAR_DIR / f"{char['id']}.json").write_text(json.dumps(char, indent=2) + "\n")


def clamp(value: float, lo: float = 0.0, hi: float | None = None) -> float:
    value = max(lo, value)
    if hi is not None:
        value = min(hi, value)
    return round(value, 2)


def apply_effects(town: dict, effects: dict) -> list[str]:
    """Apply a character's requested, validated changes to shared resources.

    `effects` is a flat dict of resource -> delta. Unknown keys are ignored so a
    hallucinated effect can never corrupt state. Returns human-readable notes for
    the day log.
    """
    notes: list[str] = []
    res = town["resources"]
    deltas = effects.get("resource_deltas", {})
    if isinstance(deltas, dict):
        for key, delta in deltas.items():
            if key in res and isinstance(delta, (int, float)):
                before = res[key]
                res[key] = clamp(before + float(delta))
                if abs(res[key] - before) >= 0.01:
                    verb = "added to" if delta > 0 else "drew from"
                    notes.append(f"{verb} {key}: {before} -> {res[key]}")
    return notes


def run_systems(town: dict) -> list[str]:
    """Advance the town's physical systems by one day. Returns log notes."""
    notes: list[str] = []
    res = town["resources"]
    sysd = town["systems"]
    pop = max(1, town.get("population", 1))

    # --- Water: well inflow into the cistern, draw-down by people + farm ----
    well_health = sysd["well"]["aquifer_health"]          # 0-1
    pump_ok = sysd["well"]["pump_working"]
    inflow = round(sysd["well"]["max_inflow"] * well_health * (1.0 if pump_ok else 0.15), 2)
    res["water"] = clamp(res["water"] + inflow, hi=sysd["cistern_capacity"])
    people_draw = round(pop * sysd["water_per_person"] * town["water_ration"], 2)
    farm_draw = round(sysd["farm"]["water_demand"] * town["water_ration"], 2)
    res["water"] = clamp(res["water"] - people_draw - farm_draw)
    notes.append(f"Water: +{inflow} from the well, -{people_draw} to people, "
                 f"-{farm_draw} to the farm; cistern now {res['water']}.")

    # The aquifer keeps slowly falling unless rested; rationing eases the strain.
    drain = 0.01 * (2.0 - town["water_ration"])
    sysd["well"]["aquifer_health"] = clamp(well_health - drain, hi=1.0)

    # --- Food: the farm produces if it has water, everyone eats -------------
    water_factor = 1.0 if res["water"] > farm_draw else 0.3
    harvest = round(sysd["farm"]["yield"] * water_factor, 2)
    res["food"] = clamp(res["food"] + harvest)
    food_eaten = round(pop * sysd["food_per_person"], 2)
    res["food"] = clamp(res["food"] - food_eaten)
    notes.append(f"Food: +{harvest} harvested, -{food_eaten} eaten; "
                 f"stores now {res['food']}.")

    # --- Sanitation & health: low water lets sanitation rot, which sickens ---
    san = sysd["sanitation"]
    if res["water"] < people_draw:
        san = clamp(san - 0.08, hi=1.0)
        notes.append("Sanitation slipped: too little water to keep things clean.")
    else:
        san = clamp(san + 0.03, hi=1.0)
    sysd["sanitation"] = san
    disease_risk = clamp((1.0 - san) * 0.5 + (0.2 if res["food"] < food_eaten else 0.0),
                         hi=1.0)
    sysd["disease_risk"] = disease_risk

    # --- Public mood: hunger, thirst, and heavy rationing breed unrest ------
    mood = town["public_mood"]
    if res["water"] < people_draw or res["food"] < food_eaten:
        mood = clamp(mood - 0.1, hi=1.0)
    if town["water_ration"] < 0.6:
        mood = clamp(mood - 0.04, hi=1.0)
    mood = clamp(mood + 0.02, hi=1.0)  # tempers back toward calm over a quiet day
    town["public_mood"] = mood
    notes.append(f"Sanitation {san}, disease risk {disease_risk}, public mood {mood}.")

    return notes
