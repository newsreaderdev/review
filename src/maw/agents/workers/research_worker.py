"""Research worker — produces structured B2B research / report deliverables.

This is the path the plan recommends for fastest revenue: turn a brief into a
high-quality structured report. The output is markdown that downstream code
can render to PDF/XLSX.
"""
from __future__ import annotations

import json
from typing import Any

from ...models import router as model_router
from ...models.clients import get_client

_SYSTEM = """You are a Senior Research Analyst producing a B2B deliverable.

Output a markdown report with this exact section skeleton:

# {Title}

## Executive Summary
3–5 bullet points.

## Methodology
- Data sources used (be specific; if assumptions were made, state them).
- Time window covered.

## Key Findings
Numbered list, each finding 1–3 sentences, evidence-backed.

## Detailed Analysis
Free-form prose with sub-headings as needed.

## Risks & Caveats
Bullet list — be honest about gaps in the data.

## Next Steps / Recommendations
Bullet list — concrete, actionable.

Hard rules:
- Never invent specific statistics, names, dates, or quotes you cannot ground.
  If unsure, say "estimate" or "directional".
- Keep total length 600–1500 words depending on brief depth.
- Output the markdown ONLY — no preamble, no closing remarks.
"""


def run(*, task_id: str, title: str, payload: dict[str, Any],
        subtask_key: str, complexity: str, prior_critique: dict[str, Any] | None = None,
        prior_content: str | None = None) -> str:
    route = model_router.route(
        "refine" if prior_content else "execute",
        "research",
        complexity,  # type: ignore[arg-type]
    )
    client = get_client(route.provider)

    user_parts = [f"Brief title: {title}", "", "Brief payload:",
                  json.dumps(payload, ensure_ascii=False, indent=2)]
    if prior_content and prior_critique:
        user_parts += [
            "",
            "----",
            "PRIOR DRAFT (to revise):",
            prior_content,
            "",
            "CRITIC FINDINGS (address every one):",
            json.dumps(prior_critique, ensure_ascii=False, indent=2),
        ]
    user = "\n".join(user_parts)

    resp = client.call(
        model=route.model, system=_SYSTEM, user=user,
        max_tokens=route.max_tokens, temperature=0.3,
        stage="refine" if prior_content else "execute",
        task_id=task_id,
    )
    return resp.text.strip()
