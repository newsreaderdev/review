"""Data worker — cleans / labels / transforms structured data, returning JSON."""
from __future__ import annotations

import json
from typing import Any

from ...models import router as model_router
from ...models.clients import get_client

_SYSTEM = """You are a Data Engineer agent.

Given an input dataset (rows or JSON) and a transformation spec, return STRICT
JSON of shape:
{
  "rows": [ {...}, {...} ],
  "schema": { "<field>": "<type>" },
  "notes": "<any caveats>"
}

Hard rules:
- Do not drop rows silently; if a row is unusable, include it with a
  "_dropped_reason" field instead.
- Types: string | number | bool | date | enum:<v1>|<v2>.
- Output JSON only.
"""


def run(*, task_id: str, title: str, payload: dict[str, Any],
        subtask_key: str, complexity: str, prior_critique: dict[str, Any] | None = None,
        prior_content: str | None = None) -> str:
    route = model_router.route(
        "refine" if prior_content else "execute",
        "data",
        complexity,  # type: ignore[arg-type]
    )
    client = get_client(route.provider)

    user_parts = [f"Job: {title}", "", "Input + spec:",
                  json.dumps(payload, ensure_ascii=False, indent=2)]
    if prior_content and prior_critique:
        user_parts += ["", "Prior output:", prior_content, "",
                       "Critique:", json.dumps(prior_critique, ensure_ascii=False, indent=2)]
    user = "\n".join(user_parts)

    resp = client.call(
        model=route.model, system=_SYSTEM, user=user,
        max_tokens=route.max_tokens, temperature=0.0,
        stage="refine" if prior_content else "execute",
        task_id=task_id,
    )
    return resp.text.strip()
