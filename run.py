#!/usr/bin/env python3
"""Advance Bellwater by exactly one day.

Usage: python run.py

Loads state.json, runs a single in-world day, writes logs/day-NNN.md, and saves
state back. Exactly one day per run — never more. If anything goes wrong, the
full traceback is written into that day's log and the run stops, so the failure
is visible and the repo is never left half-written.

The world must already be founded (state.json present). Founding is a separate,
one-time act, not something a daily run does.
"""

import json
import os
import random
import traceback
from datetime import datetime, timezone

from claudetown import engine, memory

HERE = os.path.dirname(os.path.abspath(__file__))
STATE = os.path.join(HERE, "state.json")
LOGS = os.path.join(HERE, "logs")


def load():
    with open(STATE, encoding="utf-8") as fh:
        return json.load(fh)


def save(state):
    with open(STATE, "w", encoding="utf-8") as fh:
        json.dump(state, fh, indent=2, ensure_ascii=False)
        fh.write("\n")


def log_path(day):
    return os.path.join(LOGS, f"day-{day:03d}.md")


def write_log(day, text):
    os.makedirs(LOGS, exist_ok=True)
    with open(log_path(day), "w", encoding="utf-8") as fh:
        fh.write(text)


def run_day(state):
    day = state["day"] + 1
    town = state["town"]
    characters = state["characters"]
    random.shuffle(characters)  # no fixed turn order; the morning starts where it starts

    lines = [
        f"# Bellwater — Day {day:03d}",
        "",
        f"*{datetime.now(timezone.utc).strftime('%Y-%m-%d')} · the spring at "
        f"{town['systems']['water']['flow_rate']:.0%}, cistern "
        f"{town['systems']['water']['cistern_level']:.0%}, ration "
        f"{town['water_ration']}, mood {town['public_mood']}*",
        "",
    ]

    # Morning: each person perceives and plans.
    for c in characters:
        obs = engine.perceive(c, town, day)
        plan = engine.plan(c, town, day, obs)
        lines += [f"## {c['name']} — {c['role']}", "", f"*Morning.* {obs}", "",
                  f"**The plan:** {plan}", ""]

    # Day: each person acts.
    for c in characters:
        result = engine.act(c, town, day)
        lines += [f"*{c['name']} acts.* {result}", ""]

    # Some paths cross. Pair off a couple of encounters among people who have a
    # standing with each other.
    lines += ["## What passed between people", ""]
    pairs = _encounters(characters)
    for a, b in pairs:
        line = engine.interact(a, b, town, day)
        lines += [f"**{a['name']} & {b['name']}.** {line}", ""]

    # The council meets and re-sets the ration.
    ration, reason = engine.council_ruling(town, characters, day)
    lines += ["## The council rules", "", f"**Tomorrow's ration: {ration}.** {reason}", ""]

    # Dusk: each person reflects, and some form a deeper conviction.
    lines += ["## At dusk", ""]
    for c in characters:
        r = engine.reflect(c, town, day)
        lines += [f"*{c['name']}.* {r}", ""]
        if day % 3 == 0:
            belief = engine.deepen(c, town, day)
            if belief:
                lines += [f"> {c['name']} comes to believe: *{belief}*", ""]
        memory.prune(c)

    # The world spends the day's resources and the narrator reads the new mood.
    engine._consume(town)
    town["public_mood"] = engine._read_mood(town, characters, day)

    # Keep the roster fresh for the front-end.
    town["roster"] = [c["name"] for c in characters]
    state["day"] = day
    state["last_run"] = datetime.now(timezone.utc).isoformat()

    lines += [
        "## The town, come nightfall", "",
        f"- Cistern: {town['systems']['water']['cistern_level']:.0%}  ",
        f"- Food stores: ~{town['systems']['food']['stores_days']} days  ",
        f"- Settling pond: {town['systems']['sewage']['settling_pond_load']:.0%} "
        f"({town['systems']['sewage']['overflow_risk']} risk)  ",
        f"- Tomorrow's ration: {town['water_ration']}  ",
        f"- Mood: {town['public_mood']}", "",
    ]
    return day, "\n".join(lines)


def _encounters(characters):
    """Pick a few meaningful pairings: people who already have a relationship."""
    pairs = []
    seen = set()
    pool = list(characters)
    random.shuffle(pool)
    for a in pool:
        partners = [
            b for b in characters
            if b["name"] != a["name"] and b["name"] in a.get("relationships", {})
            and frozenset((a["name"], b["name"])) not in seen
        ]
        if partners:
            b = random.choice(partners)
            pairs.append((a, b))
            seen.add(frozenset((a["name"], b["name"])))
        if len(pairs) >= max(2, len(characters) // 2):
            break
    return pairs


def main():
    if not os.path.exists(STATE):
        raise SystemExit(
            "No state.json — Bellwater has not been founded. Founding is a one-time "
            "act, separate from a daily run."
        )
    state = load()
    day = state["day"] + 1
    try:
        day, text = run_day(state)
        write_log(day, text)
        save(state)
        print(f"Day {day:03d} complete. Wrote {log_path(day)} and saved state.")
    except Exception:
        tb = traceback.format_exc()
        write_log(
            day,
            f"# Bellwater — Day {day:03d} (FAILED)\n\n"
            f"The day could not be completed. The run stopped here and the world "
            f"was left untouched.\n\n```\n{tb}\n```\n",
        )
        print(f"Day {day:03d} FAILED; traceback written to {log_path(day)}.")
        raise


if __name__ == "__main__":
    main()
