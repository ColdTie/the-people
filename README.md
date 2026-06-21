# ClaudeTown — *the town of Saltreach*

A small generative-society simulation. Saltreach is a dry-valley village built
around a single failing well; its handful of residents make their own choices,
day after day, and a reader watches the town change. The point is believability:
choices that are surprising yet consistent with who each person is, shaped by
their history and their present situation.

Every meaningful decision a character makes is produced by a model call (routed
through one wrapper), given that character's personality, remembered history, and
current circumstances. Roughly 8% of the time a character may act against type —
people surprise you. Everything the model decides is then applied to a shared
world, so water gets used, debts grow, and relationships shift.

## Running

One run advances the town by **exactly one in-world day**.

```bash
export ANTHROPIC_API_KEY=...   # required for daily runs
python3 run.py
```

- **Cold start** (no `state/`): founds the world, writes `logs/day-000.md`, and
  commits *"Founding of ClaudeTown"* — it does **not** also simulate day one.
- **Every run after:** loads state, simulates one day, writes `logs/day-NNN.md`,
  saves state, and commits *"Day NNN"*.

If a day errors, the traceback is written into that day's log and committed, so
the run never fails silently.

## Layout

```
run.py                 entry point: found the world, or advance one day
claudetown/
  llm.py               the single place the model is called (swap MODEL here)
  memory.py            per-character memory stream (recency+importance+relevance)
  agent.py             perceive -> plan -> act -> reflect, all model-driven
  sim.py               applies choices to the world; writes the day's story
  world.py             load/save JSON state
  founding.py          the authored seed: town, cast, history
state/                 JSON state (town.json, characters.json) — render-ready
logs/                  day-NNN.md, the readable story of each day
```

State is kept entirely in JSON so a browser or Godot front-end can render the
town later without changing the engine. No external dependencies — the model is
called over HTTPS with the Python standard library.
