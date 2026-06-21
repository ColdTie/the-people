"""ClaudeTown — a small generative-society simulation.

One run advances the town by exactly one in-world day. State lives as JSON under
state/; the readable story of each day is written to logs/. Every character
decision is produced by a model call routed through claudetown.llm.
"""
