"""The single place ClaudeTown talks to a language model.

Every character decision in the simulation flows through `complete()` /
`complete_json()` here, so the model is swappable in exactly one spot: the
MODEL constant below. The wrapper uses only the Python standard library
(urllib) so a fresh clone needs no `pip install` to run a day — it just needs
ANTHROPIC_API_KEY in the environment.

Do not change MODEL or the shape of this wrapper as part of a daily run; the
daily runs only *use* it.
"""

from __future__ import annotations

import json
import os
import re
import time
import urllib.error
import urllib.request

# The one place the model is chosen. Swap here, nowhere else.
MODEL = "claude-opus-4-8"

API_URL = "https://api.anthropic.com/v1/messages"
API_VERSION = "2023-06-01"

MAX_TOKENS = 1024
_RETRIES = 4


class LLMError(RuntimeError):
    """Raised when the model cannot be reached or returns nothing usable."""


def _api_key() -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise LLMError(
            "ANTHROPIC_API_KEY is not set. Daily simulation needs it to let "
            "characters make their own choices."
        )
    return key


def complete(system: str, prompt: str, *, max_tokens: int = MAX_TOKENS,
             temperature: float = 1.0) -> str:
    """Send one message and return the model's text. Retries on transient errors."""
    body = json.dumps({
        "model": MODEL,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")

    headers = {
        "content-type": "application/json",
        "x-api-key": _api_key(),
        "anthropic-version": API_VERSION,
    }

    last_err: Exception | None = None
    for attempt in range(_RETRIES):
        req = urllib.request.Request(API_URL, data=body, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            parts = [b.get("text", "") for b in payload.get("content", [])
                     if b.get("type") == "text"]
            text = "".join(parts).strip()
            if not text:
                raise LLMError("Model returned empty content.")
            return text
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            last_err = LLMError(f"HTTP {e.code} from Anthropic API: {detail}")
            # 4xx other than 429 won't get better by retrying.
            if e.code not in (429, 500, 502, 503, 504, 529):
                raise last_err
        except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as e:
            last_err = e
        if attempt < _RETRIES - 1:
            time.sleep(2 ** (attempt + 1))  # 2s, 4s, 8s
    raise LLMError(f"Model call failed after {_RETRIES} attempts: {last_err}")


def complete_json(system: str, prompt: str, *, max_tokens: int = MAX_TOKENS,
                  temperature: float = 1.0) -> dict:
    """Like complete(), but coerce the reply into a JSON object.

    Characters are asked to answer with a JSON object; models sometimes wrap it
    in prose or a code fence, so we extract the first balanced object.
    """
    raw = complete(system, prompt + "\n\nRespond with ONLY a single JSON object.",
                   max_tokens=max_tokens, temperature=temperature)
    return _extract_json(raw)


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    fence = re.search(r"```(?:json)?\s*(.*?)```", raw, re.DOTALL)
    if fence:
        raw = fence.group(1).strip()
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        pass
    # Fall back to the first balanced {...} block.
    start = raw.find("{")
    if start != -1:
        depth = 0
        for i in range(start, len(raw)):
            if raw[i] == "{":
                depth += 1
            elif raw[i] == "}":
                depth -= 1
                if depth == 0:
                    try:
                        return json.loads(raw[start:i + 1])
                    except json.JSONDecodeError:
                        break
    raise LLMError(f"Could not parse JSON from model reply: {raw[:400]}")
