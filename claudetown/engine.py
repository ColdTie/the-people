"""The engine that runs one day in Bellwater.

A day is a loop over people. Each person perceives where they stand, plans what
they mean to do, acts on it, sometimes crosses paths with a neighbor, and at
dusk reflects on what the day meant. Now and then a reflection hardens into a
belief that will steer them for many days to come. The council meets once and
re-sets the water ration, which presses back on everyone.

Every choice in here is the model's, routed through claudetown.model. The engine
only sets the stage and records what happens. Keep it that way: this file should
read like a description of a town's day, not like a script of one.
"""

import json
import random

from . import memory
from .model import ask

# Roughly one choice in twelve comes out sideways — people surprise you.
SURPRISE_CHANCE = 0.08


def _character_system(c, town):
    rels = "; ".join(
        f"{name}: {r.get('note', '')} (warmth {r.get('score', 0):+d})"
        for name, r in c.get("relationships", {}).items()
    )
    beliefs = [m["text"] for m in c.get("memories", []) if m["kind"] == "belief"]
    return (
        f"You are {c['name']}, {c.get('age', '?')} years old, the {c['role']} of "
        f"Bellwater, a small town whose spring is failing and whose people ration "
        f"water by council decree.\n\n"
        f"Who you are: {c.get('personality', '')}\n"
        f"Your temperament: {', '.join(c.get('traits', []))}.\n"
        f"Your standing: {c.get('coin', 0)} coin, health {c.get('health', 100)}/100, "
        f"usually found at {c.get('location', 'home')}.\n"
        f"Your people: {rels or 'you keep to yourself'}.\n"
        + (f"What you've come to believe: {'; '.join(beliefs)}.\n" if beliefs else "")
        + "\nStay in character. Speak plainly, as this person would. Be brief."
    )


def _surprise(c):
    if random.random() < SURPRISE_CHANCE:
        return (
            "\n\n(Today something in you tilts: you feel moved to act a little out of "
            "character — a smaller or larger swerve from what's expected of you. Let "
            "that color what you choose, without explaining it away.)"
        )
    return ""


def perceive(c, town, day):
    """What this person notices about the town this morning, in their own terms."""
    w = town["systems"]["water"]
    f = town["systems"]["food"]
    s = town["systems"]["sewage"]
    situation = (
        f"It is the morning of day {day} in Bellwater.\n"
        f"The spring's flow is {w['flow_rate']:.0%} of what it once was and "
        f"{w['spring_flow']}. The cistern sits at {w['cistern_level']:.0%}. "
        f"Today's water ration is {town['water_ration']} per person.\n"
        f"The terraces are yielding {f['terrace_yield']}; stores would last about "
        f"{f['stores_days']} days. The settling pond is {s['settling_pond_load']:.0%} "
        f"full ({s['overflow_risk']} overflow risk).\n"
        f"The public mood is {town['public_mood']}. The council head is "
        f"{town['council']['head']}; their last ruling: {town['council'].get('last_ruling', '—')}."
    )
    recalled = memory.recall(c, situation, day, limit=6)
    obs = ask(
        _character_system(c, town),
        situation
        + "\n\nWhat you carry with you:\n"
        + (memory.as_lines(recalled) or "- (little comes to mind)")
        + "\n\nIn one or two sentences, what stands out to you this morning, and how "
        "does it sit with you?",
        max_tokens=200,
    )
    memory.remember(c, "observation", obs, day, 4)
    return obs


def plan(c, town, day, observation):
    """The person's intention for the day."""
    p = ask(
        _character_system(c, town) + _surprise(c),
        f"This morning you noticed: {observation}\n\n"
        "Name your one real intention for today — a single concrete thing you mean to "
        "do in Bellwater and why it matters to you. One or two sentences.",
        max_tokens=160,
    )
    memory.remember(c, "plan", p, day, 5)
    c["today_plan"] = p
    return p


def act(c, town, day):
    """The person carries out their day. Their account becomes the day's record."""
    recalled = memory.recall(c, c.get("today_plan", ""), day, limit=5)
    result = ask(
        _character_system(c, town),
        f"Your intention today was: {c.get('today_plan', 'to get through the day')}\n\n"
        "What you have on your mind:\n"
        + (memory.as_lines(recalled) or "- (nothing in particular)")
        + "\n\nTell what you actually did today and how it went — did it work, did it "
        "cost you something, did it change how you feel? Two to four sentences, past tense.",
        max_tokens=260,
    )
    memory.remember(c, "event", result, day, 5)
    return result


def interact(a, b, town, day):
    """Two people cross paths. One short exchange, remembered by both, and it
    nudges the warmth between them."""
    setting = (
        f"You run into {b['name']} ({b['role']}) today in Bellwater, with the water "
        f"ration at {town['water_ration']} and the mood {town['public_mood']}."
    )
    rel = a.get("relationships", {}).get(b["name"], {})
    line = ask(
        _character_system(a, town),
        setting
        + f"\nWhat passes between you and {b['name']} "
        f"({rel.get('note', 'you barely know them')})? Give the gist of the exchange "
        "and where it leaves the two of you, in two or three sentences.",
        max_tokens=200,
    )
    memory.remember(a, "interaction", f"With {b['name']}: {line}", day, 5)
    memory.remember(b, "interaction", f"{a['name']} sought me out: {line}", day, 4)

    # The model judges which way the encounter tipped the relationship.
    verdict = ask(
        "You are a neutral observer of Bellwater. Answer with a single word.",
        f"This passed between {a['name']} and {b['name']}: {line}\n"
        "Did it leave them WARMER, COLDER, or SAME? One word.",
        max_tokens=8,
        temperature=0.3,
    ).strip().upper()
    shift = {"WARMER": 1, "COLDER": -1}.get(verdict.split()[0] if verdict else "", 0)
    if shift:
        for x, y in ((a, b), (b, a)):
            r = x.setdefault("relationships", {}).setdefault(
                y["name"], {"score": 0, "note": "a fellow townsfolk"}
            )
            r["score"] = max(-5, min(5, r.get("score", 0) + shift))
    return line


def reflect(c, town, day):
    """At dusk, the person makes sense of the day."""
    recalled = memory.recall(c, "today this day what happened", day, limit=7)
    r = ask(
        _character_system(c, town),
        "The day is ending. Looking back on it:\n"
        + memory.as_lines(recalled)
        + "\n\nWhat do you make of today? One honest reflection — what it told you "
        "about Bellwater, your neighbors, or yourself. Two or three sentences.",
        max_tokens=220,
    )
    memory.remember(c, "reflection", r, day, 6)
    return r


def deepen(c, town, day):
    """Layered reflection: every few days, a person steps back from the daily churn
    and asks what it all amounts to. The answer becomes a durable belief that will
    frame their choices going forward."""
    reflections = [m for m in c.get("memories", []) if m["kind"] == "reflection"]
    if len(reflections) < 3:
        return None
    recent = reflections[-6:]
    b = ask(
        _character_system(c, town),
        "Step back from the day-to-day. These are things you've come to feel lately:\n"
        + memory.as_lines(recent)
        + "\n\nWhat deeper conviction is forming in you — about the town, the water, "
        "the council, or the people around you? State it as one belief you now hold, "
        "in a single sentence.",
        max_tokens=120,
    )
    memory.remember(c, "belief", b, day, 9)
    return b


def council_ruling(town, characters, day):
    """The council meets and re-sets the water ration for the coming day. The head
    decides, weighing the cistern, the mood, and the loudest needs. This pushes
    back on everyone."""
    head_name = town["council"]["head"]
    head = next((c for c in characters if c["name"] == head_name), None)
    w = town["systems"]["water"]
    prompt = (
        f"As council head you must set tomorrow's water ration for Bellwater.\n"
        f"The cistern is at {w['cistern_level']:.0%} and the spring runs at "
        f"{w['flow_rate']:.0%} of old, and {w['spring_flow']}. Today's ration was "
        f"{town['water_ration']} per person; the mood is {town['public_mood']}.\n"
        "Decide the new ration and say it plainly. Reply as:\n"
        "RATION: <a short phrase like '6 litres per person'>\n"
        "REASON: <one sentence of justification you'd give the town>"
    )
    system = (
        _character_system(head, town)
        if head
        else "You are the pragmatic council head of drought-struck Bellwater."
    )
    reply = ask(system, prompt, max_tokens=160, temperature=0.7)
    ration, reason = town["water_ration"], reply
    for ln in reply.splitlines():
        if ln.upper().startswith("RATION:"):
            ration = ln.split(":", 1)[1].strip()
        elif ln.upper().startswith("REASON:"):
            reason = ln.split(":", 1)[1].strip()
    town["water_ration"] = ration
    town["council"]["last_ruling"] = f"Day {day}: ration set to {ration}. {reason}"
    if head:
        memory.remember(head, "event", f"I ruled: {town['council']['last_ruling']}", day, 7)
    return ration, reason


def _consume(town):
    """The town spends a day's water and food and loads the sewage pond a little
    more. Scarcity is mechanical, not narrated: the numbers move whether anyone
    likes it or not."""
    w = town["systems"]["water"]
    f = town["systems"]["food"]
    s = town["systems"]["sewage"]
    # Cistern refills by the spring's trickle, drains by use. Use scales loosely
    # with the size of the cast.
    inflow = 0.04 * w["flow_rate"]
    draw = 0.06
    w["cistern_level"] = round(max(0.0, min(1.0, w["cistern_level"] + inflow - draw)), 3)
    f["stores_days"] = max(0, f["stores_days"] - 1)
    s["settling_pond_load"] = round(min(1.0, s["settling_pond_load"] + 0.03), 3)
    s["overflow_risk"] = (
        "high" if s["settling_pond_load"] > 0.85
        else "moderate" if s["settling_pond_load"] > 0.6
        else "low"
    )


def _read_mood(town, characters, day):
    """The narrator reads the town's mood off the day's interactions."""
    recent = []
    for c in characters:
        for m in c.get("memories", []):
            if m["day"] == day and m["kind"] in ("interaction", "reflection"):
                recent.append(f"{c['name']}: {m['text']}")
    if not recent:
        return town["public_mood"]
    mood = ask(
        "You are the narrator of Bellwater. Answer with one or two words only — a mood.",
        "From the day in Bellwater, name the town's mood now (e.g. uneasy, hopeful, "
        "frayed, resolute, bitter, weary):\n" + "\n".join(recent[:12]),
        max_tokens=12,
        temperature=0.5,
    ).strip().strip(".").lower()
    return mood or town["public_mood"]
