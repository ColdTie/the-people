"""A character's memory stream.

Each memory is an observation, plan, action, interaction, or reflection stamped
with the day it happened and an importance score (1-10). Retrieval ranks memories
by a blend of three signals, in the spirit of generative-agent memory:

    score = recency + importance + relevance

* recency   - exponential decay by how many days ago the memory was formed
* importance- the model-assigned (or rule-assigned) salience, normalised
* relevance - keyword overlap between the query and the memory text

No embeddings: relevance is plain keyword overlap, which is enough for a town
this size and keeps the engine dependency-free and readable.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, asdict, field

_WORD = re.compile(r"[a-z']+")
_STOP = {
    "the", "a", "an", "and", "or", "but", "to", "of", "in", "on", "at", "for",
    "with", "is", "are", "was", "were", "be", "been", "i", "you", "he", "she",
    "it", "they", "we", "my", "his", "her", "their", "that", "this", "as",
    "from", "by", "about", "into", "over", "after", "before", "than", "so",
}


def _keywords(text: str) -> set[str]:
    return {w for w in _WORD.findall(text.lower()) if w not in _STOP and len(w) > 2}


@dataclass
class Memory:
    text: str
    day: int
    importance: int = 5
    kind: str = "observation"  # observation | plan | action | interaction | reflection

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class MemoryStream:
    memories: list[Memory] = field(default_factory=list)

    @classmethod
    def from_list(cls, raw: list[dict]) -> "MemoryStream":
        return cls([Memory(**m) for m in raw])

    def to_list(self) -> list[dict]:
        return [m.to_dict() for m in self.memories]

    def add(self, text: str, day: int, importance: int = 5,
            kind: str = "observation") -> None:
        importance = max(1, min(10, int(importance)))
        self.memories.append(Memory(text, day, importance, kind))

    def retrieve(self, query: str, now_day: int, k: int = 8,
                 decay: float = 0.5) -> list[Memory]:
        """Return the top-k memories most worth recalling for `query` today."""
        if not self.memories:
            return []
        q = _keywords(query)
        scored: list[tuple[float, Memory]] = []
        for m in self.memories:
            age = max(0, now_day - m.day)
            recency = decay ** age                       # 1.0 today, fades fast
            importance = m.importance / 10.0
            mk = _keywords(m.text)
            overlap = len(q & mk) / (len(q) + 1) if q else 0.0
            score = recency + importance + overlap
            scored.append((score, m))
        scored.sort(key=lambda s: s[0], reverse=True)
        return [m for _, m in scored[:k]]

    def recent(self, k: int = 5) -> list[Memory]:
        return self.memories[-k:]
