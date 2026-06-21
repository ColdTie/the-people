"""A character's day: perceive, plan, act, reflect — each driven by the model.

Nothing here scripts what a character does. The engine assembles what the person
can perceive (their needs, the state of the town, who and what is on their mind)
and asks the model, in that character's voice, to decide. The model's structured
reply is then applied to the world by the engine so choices have consequences.
"""

from __future__ import annotations

import json
import random

from . import llm
from .memory import MemoryStream
from .world import clamp

# Roughly 5-10% of the time a character may act out of character — people
# surprise you. The flag is passed into the prompt, not forced by the engine.
SURPRISE_CHANCE = 0.08


def _persona(char: dict) -> str:
    rel = "; ".join(
        f"{name} ({d['affinity']:+d}): {d['note']}"
        for name, d in char.get("relationships", {}).items()
    )
    return (
        f"You ARE {char['name']}, age {char['age']}, the {char['role']} of the "
        f"town of Saltreach. You are not an assistant; you are this person, and "
        f"you make your own choices.\n\n"
        f"Who you are: {char['personality']}\n"
        f"Your standing goals: {'; '.join(char.get('goals', []))}\n"
        f"Your relationships: {rel}\n\n"
        f"Stay true to this person. Act from their wants, fears, history, and "
        f"present needs, not from what is tidy or agreeable."
    )


def _needs_line(needs: dict) -> str:
    label = {0: "desperate", 25: "poor", 50: "getting by", 75: "fine", 100: "good"}
    parts = []
    for k, v in needs.items():
        tier = min(label, key=lambda t: abs(t - v))
        parts.append(f"{k} {v}/100 ({label[tier]})")
    return ", ".join(parts)


def perceive(char: dict, town: dict, stream: MemoryStream) -> str:
    """Assemble the situation this character wakes into."""
    water = town["systems"]["water"]
    food = town["systems"]["food"]
    recent_town = town.get("events", [])[-5:]
    query = (f"{char['role']} {' '.join(char.get('goals', []))} water well "
             f"{' '.join(e for e in recent_town)}")
    mems = stream.retrieve(query, town["day"], k=8)
    mem_text = "\n".join(f"- {m.text}" for m in mems) or "- (nothing surfaces)"
    town_events = "\n".join(f"- {e}" for e in recent_town) or "- (a quiet stretch)"
    return (
        f"It is day {town['day']} in Saltreach, {town['season']}.\n"
        f"The Mother Well reads {water['well_level']}/100; the ration is "
        f"{water['ration_liters']} liters a head; Salt Creek is {water['creek_state']}.\n"
        f"Grain reserve: {food['grain_store']} days. Store stock: {food['store_stock']}/100. "
        f"Town fund: {town['systems']['work']['town_fund']} coin.\n"
        f"How you feel today: {_needs_line(char['needs'])}.\n"
        f"You live at {char['home']}; your work is at/around {char['workplace']}.\n\n"
        f"Lately in town:\n{town_events}\n\n"
        f"On your mind:\n{mem_text}"
    )


def plan(char: dict, situation: str, surprise: bool) -> dict:
    system = _persona(char)
    twist = (
        "\n\nNOTE: today something in you is restless — you may make a choice "
        "that surprises even you, out of step with your usual self, as real "
        "people sometimes do. Only if it feels true."
        if surprise else ""
    )
    prompt = (
        f"{situation}{twist}\n\n"
        "Decide what you intend to do today and why. Keep it to your real "
        "concerns. Reply as JSON: "
        '{"intention": "one or two sentences in your own voice", '
        '"focus": "a few keywords for what matters most to you today"}'
    )
    return llm.complete_json(system, prompt, max_tokens=400)


def act(char: dict, situation: str, intention: str, cast_names: list[str]) -> dict:
    system = _persona(char)
    others = ", ".join(n for n in cast_names if n != char["name"])
    prompt = (
        f"{situation}\n\n"
        f"This morning you intended: {intention}\n\n"
        f"Other people in town you might deal with: {others}.\n\n"
        "Now live the day. Make concrete choices and let them cost or gain "
        "something. Reply as JSON with EXACTLY these fields:\n"
        '{\n'
        '  "narrative": "3-5 sentences, third person past tense, what you '
        'actually did today and why — vivid and specific",\n'
        '  "water_drawn": integer liters you drew from the well today (0 or more),\n'
        '  "needs_delta": {"hunger": int, "rest": int, "health": int, '
        '"water": int, "money": int, "morale": int}  (each between -20 and 20, '
        'reflecting how the day left you; omit any that did not change),\n'
        '  "money_delta": integer coin you gained (+) or spent (-),\n'
        '  "interactions": [{"name": "person you dealt with", '
        '"what": "what passed between you, one sentence", '
        '"affinity_delta": int from -15 to 15, "note": "short updated impression"}],\n'
        '  "town_effect": "optional one-line consequence for the town as a whole, '
        'or empty string",\n'
        '  "memory": {"text": "the one thing from today you will remember, in '
        'your voice", "importance": int 1-10}\n'
        "}"
    )
    return llm.complete_json(system, prompt, max_tokens=800)


def reflect(char: dict, situation: str, day_summary: str) -> dict:
    system = _persona(char)
    prompt = (
        f"{situation}\n\n"
        f"What you did today: {day_summary}\n\n"
        "It is night. Reflect on what today means for you and what you want "
        "next. Reply as JSON: "
        '{"reflections": [{"text": "a thought in your voice", "importance": '
        'int 1-10}]}  (one to three reflections).'
    )
    return llm.complete_json(system, prompt, max_tokens=500)


def should_surprise(rng: random.Random) -> bool:
    return rng.random() < SURPRISE_CHANCE
