from __future__ import annotations

import json
import re
from typing import Any


_FENCE = re.compile(r"```(?:json)?\s*(\{.*?\}|\[.*?\])\s*```", re.DOTALL)
_OBJECT = re.compile(r"(\{.*\})", re.DOTALL)


def parse_loose(text: str, *, default: Any = None) -> Any:
    """Best-effort JSON parse from LLM output. Returns `default` on failure."""
    if not text:
        return default
    candidates: list[str] = []
    m = _FENCE.search(text)
    if m:
        candidates.append(m.group(1))
    m2 = _OBJECT.search(text)
    if m2:
        candidates.append(m2.group(1))
    candidates.append(text.strip())
    for c in candidates:
        try:
            return json.loads(c)
        except Exception:
            continue
    return default
