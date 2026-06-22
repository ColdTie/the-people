"""A memory stream per character.

Nobody remembers everything at once. When a character has to decide something,
they pull up the handful of memories that matter *now* — the recent ones, the
important ones, and the ones that touch on whatever they're thinking about.

Retrieval scores each memory on three axes and adds them:
  - recency:    how long ago it happened (exponential decay over days)
  - importance: how much it mattered when it was laid down (1-10, given at write)
  - relevance:  keyword overlap with the current query (no embeddings, on purpose)

This is deliberately small and legible. It is not a vector database; it is a
person half-remembering things.
"""

import math
import re

_WORD = re.compile(r"[a-z']+")
_STOP = {
    "the", "a", "an", "and", "or", "but", "to", "of", "in", "on", "at", "for",
    "is", "are", "was", "were", "be", "been", "it", "its", "this", "that", "i",
    "you", "he", "she", "they", "we", "with", "as", "by", "from", "has", "have",
    "had", "do", "does", "did", "not", "no", "so", "if", "my", "her", "his",
}


def _tokens(text):
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 2}


def make_memory(kind, text, day, importance):
    """Build one memory. `kind` is read by the front-end, so keep it stable:
    'observation', 'plan', 'reflection', 'belief', 'event', 'interaction'."""
    return {
        "kind": kind,
        "text": text,
        "day": int(day),
        "importance": max(1, min(10, int(importance))),
        "last_recalled": int(day),
    }


def remember(character, kind, text, day, importance):
    """Append a memory to a character's stream and return it."""
    mem = make_memory(kind, text, day, importance)
    character.setdefault("memories", []).append(mem)
    return mem


def _score(mem, current_day, query_tokens):
    age = max(0, current_day - mem.get("day", current_day))
    recency = math.exp(-0.5 * age)  # half-life of ~1.4 days; the past fades
    importance = mem.get("importance", 1) / 10.0
    if query_tokens:
        mt = _tokens(mem.get("text", ""))
        overlap = len(mt & query_tokens) / max(1, len(query_tokens))
    else:
        overlap = 0.0
    return recency + importance + overlap


def recall(character, query, current_day, limit=6):
    """Return the `limit` most salient memories for `query`, freshest-bias.

    Recalling a memory refreshes it slightly — remembering keeps things alive.
    """
    mems = character.get("memories", [])
    if not mems:
        return []
    q = _tokens(query or "")
    ranked = sorted(mems, key=lambda m: _score(m, current_day, q), reverse=True)
    top = ranked[:limit]
    for m in top:
        m["last_recalled"] = current_day
    return top


def as_lines(memories):
    """Render memories as readable bullet lines for a prompt."""
    return "\n".join(f"- ({m['kind']}, day {m['day']}) {m['text']}" for m in memories)


def prune(character, keep=120):
    """Keep memory streams from growing without bound. Beliefs and high-importance
    memories are protected; the rest is trimmed oldest-and-least-important first."""
    mems = character.get("memories", [])
    if len(mems) <= keep:
        return
    protected = [m for m in mems if m["kind"] == "belief" or m["importance"] >= 8]
    ordinary = [m for m in mems if m not in protected]
    ordinary.sort(key=lambda m: (m["day"], m["importance"]))
    overflow = len(mems) - keep
    character["memories"] = protected + ordinary[overflow:]
