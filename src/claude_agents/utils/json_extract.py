""" Pull a JSON value out of text that may have prose or code fences around it.

Language models are told to reply with "only JSON" and then wrap it in ```json fences or
add a sentence of commentary anyway. This recovers the JSON from that.
"""

from __future__ import annotations

import json
from typing import Any


def extract_json(text: str) -> Any:
    text = text.strip()
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        pass

    # Slice from the first '[' or '{' to the last ']' or '}' and try that.
    start = min((i for i in (text.find("["), text.find("{")) if i != -1), default=-1)
    end = max(text.rfind("]"), text.rfind("}"))
    if start == -1 or end <= start:
        raise ValueError(f"no JSON found in text: {text[:120]!r}")
    return json.loads(text[start : end + 1])
