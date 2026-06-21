"""Advance Saltreach by exactly one day.

Loads state, walks every character through perceive -> plan -> act -> reflect,
applies the consequences of their choices to the shared world, writes the day's
story to logs/day-NNN.md, and saves updated JSON state.
"""

from __future__ import annotations

import random
from datetime import datetime, timezone

from . import agent, world
from .memory import MemoryStream

# How drawn water translates to a drop in the well's level (liters per point).
WATER_PER_POINT = 12
GRAIN_PER_DAY = 1  # days of reserve eaten each day


def _apply_needs(char: dict, delta: dict) -> None:
    for k, v in (delta or {}).items():
        if k in char["needs"]:
            char["needs"][k] = clamp_need(char["needs"][k] + int(v))


def clamp_need(v):
    return world.clamp(int(v), 0, 100)


def _apply_interactions(char: dict, interactions: list) -> list[str]:
    notes = []
    for it in interactions or []:
        name = it.get("name")
        if not name or name not in char.get("relationships", {}):
            # A first meeting or someone outside the cast — start a relationship.
            if name:
                char.setdefault("relationships", {})[name] = {"affinity": 0, "note": ""}
            else:
                continue
        rel = char["relationships"][name]
        rel["affinity"] = world.clamp(
            rel["affinity"] + int(it.get("affinity_delta", 0)), -100, 100)
        if it.get("note"):
            rel["note"] = it["note"]
        if it.get("what"):
            notes.append(f"{char['name']} & {name}: {it['what']}")
    return notes


def run_day(town: dict, characters: list[dict]) -> str:
    day = town["day"] + 1
    rng = random.Random(f"{town['name']}-{day}")
    cast_names = [c["name"] for c in characters]

    streams = {c["name"]: MemoryStream.from_json(c.get("memory")) for c in characters}

    sections = []          # per-character markdown
    interaction_log = []   # cross-character lines
    town_effects = []
    total_water = 0

    for char in characters:
        stream = streams[char["name"]]
        situation = agent.perceive(char, town, stream)

        surprise = agent.should_surprise(rng)
        plan = agent.plan(char, situation, surprise)
        intention = plan.get("intention", "").strip()

        result = agent.act(char, situation, intention, cast_names)
        narrative = result.get("narrative", "").strip()

        # Apply the day's consequences to the shared world.
        drawn = max(0, int(result.get("water_drawn", 0) or 0))
        total_water += drawn
        _apply_needs(char, result.get("needs_delta"))
        if result.get("money_delta"):
            char["needs"]["money"] = clamp_need(
                char["needs"]["money"] + int(result["money_delta"]))
        interaction_log.extend(_apply_interactions(char, result.get("interactions")))
        if result.get("town_effect"):
            town_effects.append(f"{char['name']}: {result['town_effect'].strip()}")

        mem = result.get("memory") or {}
        if mem.get("text"):
            stream.add(day, mem["text"], mem.get("importance", 4), kind="observation")

        # Reflect at day's end; reflections become higher-weighted memories.
        reflection = agent.reflect(char, situation, narrative)
        thoughts = []
        for r in reflection.get("reflections", []):
            if isinstance(r, dict) and r.get("text"):
                stream.add(day, r["text"], r.get("importance", 5), kind="reflection")
                thoughts.append(r["text"])
            elif isinstance(r, str):
                stream.add(day, r, 5, kind="reflection")
                thoughts.append(r)

        char["memory"] = stream.to_json()

        flag = " *(an unexpected turn)*" if surprise else ""
        block = [f"## {char['name']}{flag}"]
        if intention:
            block.append(f"*Intends:* {intention}")
        block.append(narrative or "_(passed the day quietly)_")
        if thoughts:
            block.append(f"> {thoughts[0]}")
        sections.append("\n\n".join(block))

    _update_systems(town, characters, total_water, town_effects)
    town["day"] = day

    log = _render_log(town, day, sections, interaction_log, total_water)
    return log


def _update_systems(town: dict, characters: list[dict], total_water: int,
                    town_effects: list[str]) -> None:
    water = town["systems"]["water"]
    recharge = water.get("daily_recharge", 4)
    drop = total_water / WATER_PER_POINT
    water["well_level"] = world.clamp(
        round(water["well_level"] + recharge - drop), 0, 100)

    # The creek fades toward summer as the well falls.
    lvl = water["well_level"]
    water["creek_state"] = ("brackish" if lvl < 35 else "low" if lvl < 60 else "fresh")

    food = town["systems"]["food"]
    food["grain_store"] = max(0, food["grain_store"] - GRAIN_PER_DAY)

    sewage = town["systems"]["sewage"]
    sewage["contamination_risk"] = (
        "high" if water["creek_state"] == "brackish"
        else "rising" if water["creek_state"] == "low" else "low")

    events = town.setdefault("events", [])
    events.append(
        f"Day {town['day'] + 1}: {total_water}L drawn from the well; "
        f"level {water['well_level']}/100, creek {water['creek_state']}, "
        f"grain {food['grain_store']} days.")
    events.extend(town_effects)
    # Keep the rolling town log from growing without bound.
    if len(events) > 60:
        del events[:-60]


def _render_log(town: dict, day: int, sections, interaction_log, total_water) -> str:
    water = town["systems"]["water"]
    food = town["systems"]["food"]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d")
    head = (
        f"# Day {day:03d} — Saltreach\n\n"
        f"*{town['season']}. Logged {stamp}.*\n\n"
        f"The Mother Well reads {water['well_level']}/100 tonight; "
        f"{total_water} liters were drawn today, and Salt Creek is "
        f"{water['creek_state']}. The grain reserve stands at {food['grain_store']} "
        f"days.\n"
    )
    body = "\n\n".join(sections)
    if interaction_log:
        woven = "\n".join(f"- {line}" for line in interaction_log)
        body += f"\n\n## Where paths crossed\n\n{woven}"
    foot = (
        "\n\n---\n\n### State of the town\n\n"
        f"- **Well:** {water['well_level']}/100 (ration {water['ration_liters']}L), "
        f"creek {water['creek_state']}\n"
        f"- **Food:** grain {food['grain_store']} days, store stock "
        f"{food['store_stock']}/100\n"
        f"- **Fund:** {town['systems']['work']['town_fund']} coin\n"
        f"- **Sewage:** {town['systems']['sewage']['contamination_risk']} "
        "contamination risk\n"
    )
    return head + "\n" + body + foot
