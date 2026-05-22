"""Stage 6: Senior Final Review — Opus terminal check, gates the human node."""
from __future__ import annotations

import json
from typing import Any

from ..models import router as model_router
from ..models.clients import get_client
from ..utils.json_util import parse_loose

_SYSTEM = """You are the Senior Reviewer (final QA before a human sees this).

You have already seen 1+ critic rounds. Now make the SHIP / NO-SHIP call.

Return STRICT JSON:

{
  "approve":     true | false,
  "ship_ready":  true | false,
  "confidence":  <0-100>,
  "notes":       "<2-4 sentences for the human approver>",
  "must_fix": [
    {"severity": "blocker"|"major", "message": "...", "suggested_fix": "..."}
  ]
}

Rules:
- approve=true & ship_ready=true ONLY when no blockers/majors remain AND
  the artifact materially answers the brief.
- If you would reject, must_fix must be non-empty.
- Output JSON only.
"""


def run(*, task_id: str, category: str, complexity: str, title: str,
        brief: dict[str, Any], artifact: str,
        prior_critiques: list[dict[str, Any]]) -> dict[str, Any]:
    route = model_router.route("senior", category, complexity)  # type: ignore[arg-type]
    client = get_client(route.provider)

    user = json.dumps({
        "title": title,
        "brief": brief,
        "artifact": artifact,
        "prior_critiques": prior_critiques,
    }, ensure_ascii=False)

    resp = client.call(
        model=route.model, system=_SYSTEM, user=user,
        max_tokens=route.max_tokens, temperature=0.0,
        stage="senior", task_id=task_id,
    )
    parsed = parse_loose(resp.text, default={})
    if not isinstance(parsed, dict) or "approve" not in parsed:
        parsed = {
            "approve": False, "ship_ready": False, "confidence": 0,
            "notes": "senior output unparseable",
            "must_fix": [{"severity": "blocker", "message": "parse failure",
                          "suggested_fix": "re-run senior"}],
        }
    parsed["_reviewer_model"] = route.model
    return parsed
