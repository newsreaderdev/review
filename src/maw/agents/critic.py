"""Stage 4: Independent Critique.

CROSS-FAMILY by design — if the worker was Anthropic, the critic is OpenAI/Google
(per the routing table). This blunts same-source blind spots.
"""
from __future__ import annotations

import json
from typing import Any

from ..models import router as model_router
from ..models.clients import get_client
from ..utils.json_util import parse_loose

_SYSTEM = """You are an independent QA reviewer.

You will receive an artifact and the original brief. Return STRICT JSON:

{
  "verdict": "pass" | "revise" | "fail",
  "score": <0-100>,
  "issues": [
    {
      "severity": "blocker" | "major" | "minor" | "nit",
      "where": "<section / line range / paragraph>",
      "message": "<what is wrong>",
      "suggested_fix": "<concrete change>"
    }
  ],
  "summary": "<one-sentence verdict>"
}

Rules:
- Be a tough reviewer. Spot fabricated stats, missing edge cases, off-brief content.
- Empty issues list is suspicious — if the artifact is truly perfect, say so
  explicitly in summary.
- "pass" only when zero blocker / major issues. "fail" = unrecoverable mismatch.
- Output JSON only.
"""


def run(*, task_id: str, category: str, complexity: str, title: str,
        brief: dict[str, Any], artifact: str) -> dict[str, Any]:
    route = model_router.route("critique", category, complexity)  # type: ignore[arg-type]
    client = get_client(route.provider)

    user = json.dumps({
        "title": title,
        "brief": brief,
        "artifact": artifact,
    }, ensure_ascii=False)

    resp = client.call(
        model=route.model, system=_SYSTEM, user=user,
        max_tokens=route.max_tokens, temperature=0.1,
        stage="critique", task_id=task_id,
    )
    parsed = parse_loose(resp.text, default={})
    if not isinstance(parsed, dict) or "verdict" not in parsed:
        parsed = {
            "verdict": "revise", "score": 50,
            "issues": [{"severity": "major", "where": "—",
                        "message": "critic output unparseable",
                        "suggested_fix": "re-run critic"}],
            "summary": "parse failure",
        }
    parsed["_reviewer_model"] = route.model
    return parsed
