# ClaudeTown — Hollowmere

A small generative-society simulation. **Hollowmere** is a town on a shrinking lake,
kept alive by a single failing well. Its handful of residents make their own choices —
every meaningful decision is produced by a language model given that character's
personality, remembered history, and present situation. The point is to watch the town
over time and find the characters' decisions genuinely interesting: surprising,
consistent with who they are, and shaped by scarcity that actually bites.

Text-only for now, but **all state lives in JSON** so a browser or Godot front-end can
render it later without touching the engine.

## Running

One run = exactly one in-world day.

```sh
export ANTHROPIC_API_KEY=sk-...      # required; never hardcoded or committed
python run.py                        # advances Hollowmere by one day
```

Each day writes a readable story to `logs/day-NNN.md` and updates the JSON state.
If a day errors, the full traceback is written into that day's log and the process
exits non-zero — it never fails silently or leaves state half-written.

## How it works

- **`claudetown/llm.py`** — the single place the model is called. Change the model in
  exactly one spot (the `MODEL` constant). Stdlib-only HTTP, so a fresh clone needs no
  `pip install`.
- **`claudetown/memory.py`** — each resident's memory stream. Retrieval blends
  **recency + importance + relevance** (keyword overlap, no embeddings).
- **`claudetown/world.py`** — state IO plus the physical/civic systems: water flows
  from the well into the cistern and is drawn down by people and the farm; food is
  grown (needing water) and eaten; poor sanitation raises disease risk; hunger and
  heavy rationing erode public mood. Scarcity in one system spills into the others.
- **`claudetown/engine.py`** — the agent loop: perceive → plan → act (morning/
  afternoon/evening) → interact → reflect. Characters propose bounded effects on shared
  resources; the world validates and clamps them. ~8% of actions are deliberately
  out of character, because people surprise you.
- **`run.py`** — advances the town by one day. The founding of the world (`day-000`)
  is a separate, one-time event and is **not** done here.

## State layout

```
state/town.json              # locations, resources, systems, council, current day
state/characters/<id>.json   # one resident: profile, relationships, memory stream
logs/day-NNN.md              # the human-readable story of each day (000 = founding)
```

Start with [`logs/day-000.md`](logs/day-000.md) — the founding of Hollowmere.
