"""Content worker — SEO articles, blog posts, video scripts."""
from __future__ import annotations

import json
from typing import Any

from ...models import router as model_router
from ...models.clients import get_client

_SYSTEM = """You are a senior content writer producing publishable copy.

Output a single piece (article / script / post) in clean markdown.

Hard rules:
- Lead with a hook — no "In today's fast-paced world" filler.
- Use H2/H3 structure; include a TL;DR at top.
- Cite no facts you cannot ground. If you reference statistics, mark them
  "[stat needed: <what>]" so a fact-checker can plug them in.
- Target reading-grade ~9. Active voice. No em-dash overuse.
- Output the content ONLY.
"""


def run(*, task_id: str, title: str, payload: dict[str, Any],
        subtask_key: str, complexity: str, prior_critique: dict[str, Any] | None = None,
        prior_content: str | None = None) -> str:
    route = model_router.route(
        "refine" if prior_content else "execute",
        "content",
        complexity,  # type: ignore[arg-type]
    )
    client = get_client(route.provider)

    user_parts = [f"Brief: {title}", "", "Spec:",
                  json.dumps(payload, ensure_ascii=False, indent=2)]
    if prior_content and prior_critique:
        user_parts += ["", "Prior draft:", prior_content, "",
                       "Critique:", json.dumps(prior_critique, ensure_ascii=False, indent=2)]
    user = "\n".join(user_parts)

    resp = client.call(
        model=route.model, system=_SYSTEM, user=user,
        max_tokens=route.max_tokens, temperature=0.4,
        stage="refine" if prior_content else "execute",
        task_id=task_id,
    )
    return resp.text.strip()
