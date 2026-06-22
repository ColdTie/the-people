#!/usr/bin/env python3
"""Advance Hollowmere by exactly ONE day.

Usage: python run.py

This is the daily simulation. It loads the town and its residents, lives one day
through them (perceive -> plan -> act -> interact -> reflect, all driven by the
model), writes a readable story to logs/day-NNN.md, and saves the updated JSON
state. The founding of the world is NOT done here — if no town exists, this exits
with instructions, because cold start is a separate, hand-authored event.

If anything errors mid-day, the full traceback is written into that day's log so
the failure is never silent, and the process exits non-zero.
"""

from __future__ import annotations

import random
import sys
import traceback
from itertools import combinations

from claudetown import engine, world
from claudetown.memory import MemoryStream


def _log_path(day: int):
    return world.LOG_DIR / f"day-{day:03d}.md"


def main() -> int:
    if not world.town_exists():
        print("No town found. Hollowmere has not been founded yet.\n"
              "Cold start is a separate step (see logs/day-000.md once founded).",
              file=sys.stderr)
        return 1

    town = world.load_town()
    characters = world.load_characters()
    town["day"] = int(town.get("day", 0)) + 1
    day = town["day"]
    world.LOG_DIR.mkdir(parents=True, exist_ok=True)

    streams = {c["id"]: MemoryStream.from_list(c.get("memories", []))
               for c in characters}
    sections: list[str] = []

    try:
        random.shuffle(characters)  # no fixed turn order privileges anyone

        # 1. Each resident plans, then lives the day block by block.
        block_records: dict[str, list[dict]] = {c["id"]: [] for c in characters}
        plans: dict[str, str] = {}
        for c in characters:
            stream = streams[c["id"]]
            plans[c["id"]] = engine.plan_day(c, town, stream)
            c["plan"] = plans[c["id"]]
            for block in engine.BLOCKS:
                c["_block"] = block
                others_here = [o["name"] for o in characters
                               if o["id"] != c["id"] and o["location"] == c["location"]]
                result = engine.act(c, town, stream, c["plan"], others_here)
                block_records[c["id"]].append({"block": block, **result})
            c.pop("_block", None)

        # 2. People who ended the day in the same place exchange words.
        exchanges: list[str] = []
        for a, b in combinations(characters, 2):
            if a["location"] == b["location"]:
                line = engine.interact(a, b, town, streams)
                if line:
                    exchanges.append(f"**{a['name']} & {b['name']}** "
                                     f"(at {a['location']}): {line}")

        # 3. The town's systems tick forward; scarcity bites or eases.
        system_notes = world.run_systems(town)

        # 3b. The council head re-decides tomorrow's water ration in light of today.
        head_name = town.get("council", {}).get("head")
        head = next((c for c in characters if c["name"] == head_name), None)
        ruling = None
        if head is not None:
            ruling = engine.council_decision(head, town, streams[head["id"]],
                                             system_notes)

        # 4. Everyone reflects on the day, and may distil a durable belief.
        reflections: dict[str, str] = {}
        beliefs: dict[str, str] = {}
        for c in characters:
            reflections[c["id"]] = engine.reflect(c, town, streams[c["id"]])
            belief = engine.maybe_synthesize_belief(c, town, streams[c["id"]])
            if belief:
                beliefs[c["id"]] = belief

        # 5. Persist memory streams back onto the characters and save.
        town["roster"] = sorted(c["id"] for c in characters)
        for c in characters:
            c["memories"] = streams[c["id"]].to_list()
            c.pop("plan", None)
            world.save_character(c)
        world.save_town(town)

        # 6. Write the day's story.
        sections.append(f"# Hollowmere — Day {day}\n")
        sections.append("## What people did\n")
        for c in sorted(characters, key=lambda x: x["name"]):
            sections.append(f"### {c['name']} — {c['role']}\n")
            sections.append(f"*Plan:* {plans[c['id']]}")
            for rec in block_records[c["id"]]:
                sections.append(f"- **{rec['block'].title()}:** {rec['narrative']}")
            sections.append(f"\n*By nightfall:* {reflections[c['id']]}")
            if c["id"] in beliefs:
                sections.append(f"\n*A conviction settles in:* {beliefs[c['id']]}\n")
            else:
                sections.append("")
        if exchanges:
            sections.append("## Where paths crossed\n")
            sections.extend(exchanges)
            sections.append("")
        if ruling:
            sections.append("## From the Council Stone\n")
            sections.append(
                f"{head_name} set tomorrow's water ration to "
                f"**{int(ruling['new']*100)}%** (it had been "
                f"{int(ruling['old']*100)}%). {ruling['rationale']}\n")
        sections.append("## The town itself\n")
        sections.extend(f"- {n}" for n in system_notes)

        _log_path(day).write_text("\n".join(sections) + "\n")
        print(f"Day {day} complete. Log at {_log_path(day)}")
        return 0

    except Exception:
        tb = traceback.format_exc()
        crash = (f"# Hollowmere — Day {day} (FAILED)\n\n"
                 "The day could not be completed. Full traceback:\n\n"
                 f"```\n{tb}\n```\n")
        _log_path(day).write_text(crash)
        print(tb, file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
