"""The agent loop: how a resident lives one day.

For each character we run perceive -> plan -> act (a few blocks) -> reflect, and
between characters we let people who share a location interact. Every meaningful
choice is an API call given the character's personality, retrieved memories, and
present situation. A small random chance nudges someone to act out of character,
because real people surprise you.

Effects on the shared world are constrained: the model may propose `resource_deltas`
against known resources, and world.apply_effects clamps and validates them. The
narrative is free; the consequences are bounded.
"""

from __future__ import annotations

import random

from . import world
from .llm import complete, complete_json
from .memory import MemoryStream

BLOCKS = ["morning", "afternoon", "evening"]
OOC_CHANCE = 0.08  # ~8% chance a character does something unexpected


def _persona(char: dict) -> str:
    traits = ", ".join(char.get("traits", []))
    rel_lines = []
    for other, feeling in char.get("relationships", {}).items():
        rel_lines.append(f"  - {other}: {feeling}")
    rels = "\n".join(rel_lines) if rel_lines else "  (none recorded)"
    return (
        f"You are {char['name']}, {char['role']} in the town of Hollowmere.\n"
        f"Personality: {traits}.\n"
        f"Background: {char['bio']}\n"
        f"Your current goals: {char.get('goals', 'get through the day')}.\n"
        f"How you feel about the other townsfolk:\n{rels}\n"
        "Stay true to who you are. Be specific and human. You are not a helpful "
        "assistant here — you are this person, with their flaws and wants."
    )


def _situation(char: dict, town: dict, others_here: list[str]) -> str:
    res = town["resources"]
    sysd = town["systems"]
    company = ", ".join(others_here) if others_here else "no one in particular"
    return (
        f"Today is day {town['day']} in Hollowmere.\n"
        f"You are at: {char['location']}, with {company} nearby.\n"
        f"Town water in the cistern: {res['water']} (ration set to "
        f"{int(town['water_ration']*100)}%). Food stores: {res['food']}. "
        f"Coin in the town purse: {res.get('coin', 0)}.\n"
        f"The well's aquifer health is {sysd['well']['aquifer_health']} and the "
        f"pump is {'working' if sysd['well']['pump_working'] else 'broken'}. "
        f"Sanitation is {sysd['sanitation']}, disease risk {sysd['disease_risk']}, "
        f"and the public mood is {town['public_mood']}.\n"
        f"Your own coin: {char.get('coin', 0)}, your health: {char.get('health', 1.0)}."
    )


def plan_day(char: dict, town: dict, stream: MemoryStream) -> str:
    relevant = stream.retrieve("plan for today goals worries", town["day"], k=6)
    mem_text = "\n".join(f"- {m.text}" for m in relevant) or "- (nothing comes to mind)"
    prompt = (
        f"{_situation(char, town, [])}\n\n"
        f"What's on your mind, from memory:\n{mem_text}\n\n"
        "Make a short plan for your day in 2-3 sentences. What do you most want "
        "to get done, and why?"
    )
    plan = complete(_persona(char), prompt, max_tokens=300)
    stream.add(f"Day {town['day']} plan: {plan}", town["day"], importance=6, kind="plan")
    return plan


def act(char: dict, town: dict, stream: MemoryStream, plan: str,
        others_here: list[str]) -> dict:
    """One action block. Returns {narrative, effects} and mutates the world."""
    quirk = ""
    if random.random() < OOC_CHANCE:
        quirk = ("\n\n(Today, unexpectedly, you feel like doing something out of "
                 "character — follow that impulse.)")
    relevant = stream.retrieve(plan + " " + char["location"], town["day"], k=6)
    mem_text = "\n".join(f"- {m.text}" for m in relevant) or "- (nothing relevant)"
    resources = ", ".join(town["resources"].keys())
    prompt = (
        f"{_situation(char, town, others_here)}\n\n"
        f"Your plan for today: {plan}\n\n"
        f"Relevant memories:\n{mem_text}\n\n"
        f"It is now {char['_block']}. Decide your single most important action for "
        "this part of the day, in keeping with who you are and what the town needs "
        "or denies you." + quirk + "\n\n"
        "Return JSON with keys: "
        '"narrative" (1-3 vivid sentences, third person, what you do and why), '
        '"location" (where you end up), '
        '"importance" (1-10, how memorable this was for you), '
        f'"resource_deltas" (object mapping any of [{resources}] to a number, '
        "positive if you add to the town's stock, negative if you consume or spend; "
        "use {} if you change nothing)."
    )
    try:
        result = complete_json(_persona(char), prompt, max_tokens=400)
    except Exception as e:  # a single bad block should not end the day
        result = {"narrative": f"{char['name']} spent the {char['_block']} quietly. "
                               f"({type(e).__name__})", "resource_deltas": {}}
    narrative = str(result.get("narrative", "")).strip() or f"{char['name']} idled."
    if isinstance(result.get("location"), str) and result["location"].strip():
        char["location"] = result["location"].strip()
    notes = world.apply_effects(town, result)
    importance = result.get("importance", 5)
    stream.add(f"Day {town['day']} {char['_block']}: {narrative}", town["day"],
               importance=importance, kind="action")
    result["_notes"] = notes
    result["narrative"] = narrative
    return result


def interact(a: dict, b: dict, town: dict,
             streams: dict[str, MemoryStream]) -> str | None:
    """A brief exchange between two people at the same place; may shift feelings."""
    prompt = (
        f"{a['name']} ({a['role']}) and {b['name']} ({b['role']}) meet at "
        f"{a['location']} on day {town['day']} in Hollowmere, where water is "
        f"{town['resources']['water']} and the ration is "
        f"{int(town['water_ration']*100)}%.\n"
        f"{a['name']} thinks of {b['name']} as: "
        f"{a['relationships'].get(b['name'], 'a fellow townsperson')}.\n"
        f"{b['name']} thinks of {a['name']} as: "
        f"{b['relationships'].get(a['name'], 'a fellow townsperson')}.\n\n"
        "Write their exchange. Return JSON with keys: "
        '"exchange" (2-4 sentences of what passes between them), '
        f'"{a["id"]}_feeling" (a short new one-line feeling {a["name"]} now holds '
        f'about {b["name"]}), '
        f'"{b["id"]}_feeling" (a short new one-line feeling {b["name"]} now holds '
        f'about {a["name"]}).'
    )
    system = ("You are a careful narrator of a small town's social life. Keep people "
              "consistent with how they already feel, but let real conversations "
              "change them a little.")
    try:
        result = complete_json(system, prompt, max_tokens=400)
    except Exception:
        return None
    exchange = str(result.get("exchange", "")).strip()
    fa = result.get(f"{a['id']}_feeling")
    fb = result.get(f"{b['id']}_feeling")
    if isinstance(fa, str) and fa.strip():
        a["relationships"][b["name"]] = fa.strip()
    if isinstance(fb, str) and fb.strip():
        b["relationships"][a["name"]] = fb.strip()
    if exchange:
        streams[a["id"]].add(f"Day {town['day']}: talked with {b['name']}. {exchange}",
                             town["day"], importance=6, kind="interaction")
        streams[b["id"]].add(f"Day {town['day']}: talked with {a['name']}. {exchange}",
                             town["day"], importance=6, kind="interaction")
    return exchange or None


def reflect(char: dict, town: dict, stream: MemoryStream) -> str:
    today = [m for m in stream.memories if m.day == town["day"]]
    recap = "\n".join(f"- {m.text}" for m in today) or "- a quiet, unremarkable day"
    prompt = (
        f"The day is ending. Here is what happened to you today:\n{recap}\n\n"
        "Reflect as yourself: what does today mean for you, what did you learn or "
        "decide, and what do you now intend to do tomorrow? 2-3 honest sentences."
    )
    reflection = complete(_persona(char), prompt, max_tokens=300)
    stream.add(f"Day {town['day']} reflection: {reflection}", town["day"],
               importance=8, kind="reflection")
    return reflection
