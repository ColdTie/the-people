"""A memory stream per character: store observations and reflections, and
retrieve the most pertinent ones for a given moment.

Retrieval mirrors the generative-agents recipe with keyword matching instead of
embeddings (no external deps): each memory is scored by

    score = w_recency * recency + w_importance * importance + w_relevance * relevance

- recency: exponential decay in the number of in-world days since the memory.
- importance: a 1-10 weight set when the memory is created.
- relevance: fraction of the query's keywords that the memory mentions.

The three component scores are normalised to 0-1 before weighting so no single
term silently dominates.
"""

from __future__ import annotations

import math
import re
from dataclasses import dataclass, field, asdict
from typing import Iterable

_STOP = {
    "the", "a", "an", "and", "or", "but", "of", "to", "in", "on", "at", "for",
    "with", "is", "are", "was", "were", "be", "been", "it", "its", "this",
    "that", "they", "them", "their", "i", "you", "he", "she", "we", "his",
    "her", "him", "my", "your", "our", "as", "by", "from", "about", "into",
    "over", "than", "then", "so", "if", "not", "no", "do", "did", "has", "had",
    "have", "will", "would", "can", "could", "what", "who", "when", "where",
}

RECENCY_DECAY = 0.92  # per day
W_RECENCY, W_IMPORTANCE, W_RELEVANCE = 1.0, 1.0, 1.2


def keywords(text: str) -> list[str]:
    words = re.findall(r"[a-zA-Z][a-zA-Z'-]+", text.lower())
    return [w for w in words if w not in _STOP and len(w) > 2]


@dataclass
class Memory:
    id: int
    day: int
    text: str
    importance: int          # 1-10
    kind: str                # "observation" | "reflection" | "plan"
    keywords: list[str] = field(default_factory=list)

    @classmethod
    def make(cls, mid: int, day: int, text: str, importance: int,
             kind: str = "observation") -> "Memory":
        imp = max(1, min(10, int(importance)))
        return cls(id=mid, day=day, text=text.strip(), importance=imp,
                   kind=kind, keywords=keywords(text))


class MemoryStream:
    def __init__(self, memories: Iterable[dict] | None = None,
                 next_id: int = 1) -> None:
        self.memories: list[Memory] = [Memory(**m) for m in (memories or [])]
        self.next_id = next_id

    def add(self, day: int, text: str, importance: int,
            kind: str = "observation") -> Memory:
        mem = Memory.make(self.next_id, day, text, importance, kind)
        self.memories.append(mem)
        self.next_id += 1
        return mem

    def retrieve(self, query: str, today: int, k: int = 8) -> list[Memory]:
        if not self.memories:
            return []
        q = set(keywords(query))
        scored: list[tuple[float, Memory]] = []
        for m in self.memories:
            recency = RECENCY_DECAY ** max(0, today - m.day)
            importance = m.importance / 10.0
            if q and m.keywords:
                overlap = len(q & set(m.keywords))
                relevance = overlap / len(q)
            else:
                relevance = 0.0
            score = (W_RECENCY * recency + W_IMPORTANCE * importance
                     + W_RELEVANCE * relevance)
            scored.append((score, m))
        scored.sort(key=lambda s: s[0], reverse=True)
        return [m for _, m in scored[:k]]

    def recent(self, k: int = 5) -> list[Memory]:
        return sorted(self.memories, key=lambda m: m.id, reverse=True)[:k]

    def to_json(self) -> dict:
        return {"next_id": self.next_id,
                "memories": [asdict(m) for m in self.memories]}

    @classmethod
    def from_json(cls, data: dict | None) -> "MemoryStream":
        data = data or {}
        return cls(memories=data.get("memories", []),
                   next_id=data.get("next_id", 1))
