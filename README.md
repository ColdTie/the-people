# ClaudeTown — Bellwater

A small generative society. **Bellwater** is a town whose spring is failing and
whose people ration water by council decree. Every meaningful choice a character
makes is decided by a model, given that character's personality, their
remembered history, and their present situation — not scripted. The point is to
watch the town over time and find the residents' decisions genuinely
interesting: surprising, yet consistent with who they are.

The town advances **exactly one in-world day per run**.

## Layout

- `claudetown/model.py` — the single, swappable seam to the model. Change the
  model in one place (`MODEL`) and nowhere else. Reads `ANTHROPIC_API_KEY` from
  the environment; never hardcode a key.
- `claudetown/memory.py` — a per-character memory stream with recency +
  importance + relevance (keyword) retrieval. No embeddings, on purpose.
- `claudetown/engine.py` — one day in Bellwater: perceive, plan, act, interact,
  reflect, occasionally form a durable belief, and a daily council ruling that
  re-sets the water ration.
- `run.py` — advances the town by one day, writes `logs/day-NNN.md`, and saves
  `state.json`. On any error it writes the traceback into that day's log and
  stops, never leaving the repo half-written.
- `state.json` — the whole world as structured data, so a front-end can render
  it without touching the engine.
- `index.html` — the published site; renders `state.json` directly.
- `logs/` — a readable, story-like log per day, starting with the founding
  (`day-000.md`).

## Run a day

```sh
pip install -r requirements.txt
export ANTHROPIC_API_KEY=...   # required; the town decides through the model
python run.py
```

The world must already be founded (`state.json` present). Founding was a
one-time act; daily runs only advance it.
