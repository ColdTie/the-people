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


# Stanford's agents reflect not every day but when enough has piled up, and those
# reflections layer into durable conclusions that behave like personality. We carry
# a per-character "reflection debt" that grows with each memory's importance; when
# it crosses the threshold, the character synthesises one settled belief.
REFLECTION_THRESHOLD = 60


def maybe_synthesize_belief(char: dict, town: dict,
                            stream: MemoryStream) -> str | None:
    """If enough has happened, distil a durable belief from salient memories."""
    today_weight = sum(m.importance for m in stream.memories if m.day == town["day"])
    debt = char.get("reflection_debt", 0) + today_weight
    if debt < REFLECTION_THRESHOLD:
        char["reflection_debt"] = debt
        return None
    char["reflection_debt"] = 0
    salient = stream.retrieve(
        f"who I am, the people of Hollowmere, the water, what I have learned",
        town["day"], k=10)
    mem_text = "\n".join(f"- {m.text}" for m in salient)
    prompt = (
        f"Look back across what you have lived through:\n{mem_text}\n\n"
        "Step back from any single day. State ONE durable conviction you now hold "
        "about Hollowmere, its future, or a particular person in it — the kind of "
        "settled belief that shapes how you'll act from now on. One or two sentences."
    )
    try:
        belief = complete(_persona(char), prompt, max_tokens=200)
    except Exception:
        return None
    stream.add(f"Belief (formed day {town['day']}): {belief}", town["day"],
               importance=9, kind="belief")
    return belief


def council_decision(head: dict, town: dict, stream: MemoryStream,
                     system_notes: list[str]) -> dict | None:
    """The council head re-decides tomorrow's water ration in light of today.

    The ration is the town's central rule and its sharpest tension. Letting it be
    re-chosen each day — rather than fixed forever — is what makes the choice carry
    consequences. The decision is bounded (30%-100%) and validated.
    """
    res = town["resources"]
    sysd = town["systems"]
    notes = "\n".join(f"- {n}" for n in system_notes)
    relevant = stream.retrieve("water ration cistern well fields unrest decision",
                               town["day"], k=6)
    mem_text = "\n".join(f"- {m.text}" for m in relevant) or "- (nothing specific)"
    prompt = (
        f"As head of the council, you must set the water ration for tomorrow. "
        f"Today's ration was {int(town['water_ration']*100)}%.\n"
        f"After today the cistern holds {res['water']} (capacity "
        f"{sysd['cistern_capacity']}), food stores are {res['food']}, the aquifer "
        f"is at {sysd['well']['aquifer_health']}, sanitation {sysd['sanitation']}, "
        f"disease risk {sysd['disease_risk']}, public mood {town['public_mood']}.\n"
        f"What today did to the town:\n{notes}\n\n"
        f"On your mind:\n{mem_text}\n\n"
        "Decide. A tighter ration saves water but starves the fields and angers "
        "people; a looser one calms them but empties the cistern faster. Return "
        'JSON with keys: "ration" (a number between 0.3 and 1.0), "rationale" '
        "(1-2 sentences, in your own voice, for the day's record)."
    )
    try:
        result = complete_json(_persona(head), prompt, max_tokens=300)
        new_ration = float(result.get("ration", town["water_ration"]))
    except Exception:
        return None
    new_ration = max(0.3, min(1.0, round(new_ration, 2)))
    old = town["water_ration"]
    town["water_ration"] = new_ration
    rationale = str(result.get("rationale", "")).strip()
    stream.add(
        f"Day {town['day']} council ruling: set the ration to "
        f"{int(new_ration*100)}% (was {int(old*100)}%). {rationale}",
        town["day"], importance=8, kind="reflection")
    return {"old": old, "new": new_ration, "rationale": rationale}

