"""The single, swappable seam between ClaudeTown and the model.

Every decision a character makes in Bellwater passes through here. If you want
to change which model animates the town, change MODEL — and only MODEL. Nothing
else in the engine should know the model's name.

The API key is read from the ANTHROPIC_API_KEY environment variable. It is never
hardcoded and never written to the repo. If the key is missing, ask() raises —
loudly, on purpose — so a daily run fails into the log instead of inventing a
silent, keyless reality.
"""

import os

# The one place the model is named. Do not rework the architecture around this;
# to swap the mind of the town, change this constant and nothing else.
MODEL = "claude-sonnet-4-6"

# Conservative defaults. Characters speak and decide in short bursts.
MAX_TOKENS = 700
TEMPERATURE = 1.0


class ModelError(RuntimeError):
    """Raised when the model cannot be reached or is misconfigured."""


def _client():
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise ModelError(
            "ANTHROPIC_API_KEY is not set. ClaudeTown decides through the model; "
            "without a key there is no town to advance. Set the variable and rerun."
        )
    try:
        import anthropic
    except ImportError as exc:  # pragma: no cover
        raise ModelError(
            "The 'anthropic' package is not installed. Run: pip install anthropic"
        ) from exc
    return anthropic.Anthropic(api_key=key)


def ask(system, prompt, max_tokens=MAX_TOKENS, temperature=TEMPERATURE):
    """Ask the model one question and return its text.

    `system` frames who is answering (a character, the council, the narrator).
    `prompt` is the situation they are responding to. The return is plain text;
    callers that want structure ask for it in the prompt and parse the reply.
    """
    client = _client()
    try:
        msg = client.messages.create(
            model=MODEL,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system,
            messages=[{"role": "user", "content": prompt}],
        )
    except Exception as exc:  # surface provider errors into the day's log
        raise ModelError(f"Model call failed: {exc}") from exc
    return "".join(
        block.text for block in msg.content if getattr(block, "type", None) == "text"
    ).strip()
