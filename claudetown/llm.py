"""The single place ClaudeTown talks to a language model.

Every model call in the whole simulation routes through `complete()` (free text)
or `complete_json()` (structured output). To swap models, change MODEL below and
nothing else. The API key is read from the environment at call time and is never
written to disk or the repo.

This wrapper uses only the standard library (urllib) so a fresh clone needs no
pip install to run.
"""

from __future__ import annotations

import json
import os
import time
import urllib.error
import urllib.request

# --- The one knob. Change the model here and only here. ---------------------
MODEL = "claude-sonnet-4-6"
API_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"
MAX_TOKENS = 1024


class LLMError(RuntimeError):
    """Raised when the model cannot be reached or returns nothing usable."""


def _api_key() -> str:
    key = os.environ.get("ANTHROPIC_API_KEY")
    if not key:
        raise LLMError(
            "ANTHROPIC_API_KEY is not set. The simulation needs it to let "
            "characters make their own choices."
        )
    return key


def complete(system: str, prompt: str, *, max_tokens: int = MAX_TOKENS,
             temperature: float = 1.0) -> str:
    """Send a single-turn message and return the model's text reply."""
    body = json.dumps({
        "model": MODEL,
        "max_tokens": max_tokens,
        "temperature": temperature,
        "system": system,
        "messages": [{"role": "user", "content": prompt}],
    }).encode("utf-8")

    req = urllib.request.Request(API_URL, data=body, method="POST")
    req.add_header("x-api-key", _api_key())
    req.add_header("anthropic-version", ANTHROPIC_VERSION)
    req.add_header("content-type", "application/json")

    last_err: Exception | None = None
    for attempt in range(4):  # retry transient network / rate-limit errors
        try:
            with urllib.request.urlopen(req, timeout=120) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
            parts = [b.get("text", "") for b in payload.get("content", [])
                     if b.get("type") == "text"]
            text = "".join(parts).strip()
            if not text:
                raise LLMError("Model returned an empty response.")
            return text
        except urllib.error.HTTPError as e:
            detail = e.read().decode("utf-8", "replace")
            last_err = LLMError(f"HTTP {e.code} from model API: {detail}")
            if e.code in (429, 500, 502, 503, 529):
                time.sleep(2 ** attempt)
                continue
            raise last_err
        except (urllib.error.URLError, TimeoutError) as e:
            last_err = LLMError(f"Network error reaching model API: {e}")
            time.sleep(2 ** attempt)
    raise last_err if last_err else LLMError("Unknown model failure.")


def complete_json(system: str, prompt: str, *, max_tokens: int = MAX_TOKENS,
                  temperature: float = 1.0) -> dict:
    """Like `complete`, but coerce the reply into a JSON object.

    We ask the model for JSON and then defensively extract the first {...} block,
    so a stray sentence around the JSON does not crash the day.
    """
    guard = ("\n\nRespond with a single valid JSON object and nothing else. "
             "Do not wrap it in markdown fences.")
    raw = complete(system, prompt + guard, max_tokens=max_tokens,
                   temperature=temperature)
    return _extract_json(raw)


def _extract_json(raw: str) -> dict:
    raw = raw.strip()
    if raw.startswith("```"):
        raw = raw.strip("`")
        if raw.lower().startswith("json"):
            raw = raw[4:]
    try:
        return json.loads(raw)
    except json.JSONDecodeError:
        start = raw.find("{")
        end = raw.rfind("}")
        if start != -1 and end != -1 and end > start:
            return json.loads(raw[start:end + 1])
        raise LLMError(f"Could not parse JSON from model reply: {raw[:200]!r}")
