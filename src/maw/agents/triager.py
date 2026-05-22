"""Stage 2: Triage — classify, estimate complexity, decompose into subtasks."""
from __future__ import annotations

import json
from typing import Any

from ..models import router as model_router
from ..models.clients import get_client
from ..storage import db
from ..utils.json_util import parse_loose

_SYSTEM = """You are a Triage agent for an autonomous AI work pipeline.
Given a scraped task, return STRICT JSON with these fields:
{
  "category":   "code" | "content" | "data" | "research" | "unknown",
  "complexity": "simple" | "medium" | "complex",
  "accept":     true | false,
  "rationale":  "<one sentence>",
  "subtasks": [
    {"key": "<slug>", "goal": "<imperative sentence>", "deliverable": "<artifact name>"}
  ],
  "estimated_value_usd": <number or null>,
  "estimated_hours_human": <number or null>
}

Rules:
- If the task is spam, illegal, NSFW, or out of our scope: accept=false.
- "complex" only when multi-file code, security-sensitive, or >2000 word output.
- Keep subtasks <= 4. For research / single-deliverable tasks, a single subtask is fine.
- Output JSON only. No prose, no markdown fences.
"""


def run(*, task_id: str, title: str, payload: dict[str, Any],
        reward_usd: float | None) -> dict[str, Any]:
    route = model_router.route("triage", "research", "medium")
    client = get_client(route.provider)

    user = json.dumps(
        {"title": title, "payload": payload, "reward_usd": reward_usd},
        ensure_ascii=False,
    )
    resp = client.call(
        model=route.model, system=_SYSTEM, user=user,
        max_tokens=route.max_tokens, temperature=0.1,
        stage="triage", task_id=task_id,
    )
    parsed = parse_loose(resp.text, default={})
    if not isinstance(parsed, dict) or "category" not in parsed:
        parsed = {
            "category": "unknown", "complexity": "medium", "accept": False,
            "rationale": "triage parse failure", "subtasks": [],
            "estimated_value_usd": None, "estimated_hours_human": None,
        }
    db.set_triage(task_id, parsed.get("category", "unknown"), parsed)
    return parsed
