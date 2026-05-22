"""Code worker — produces a unified-diff patch given an issue brief.

MVP scope: only generates the patch string. Applying it to a repo and opening
a PR is left to a separate scrapers/github_issues.py implementation.
"""
from __future__ import annotations

import json
from typing import Any

from ...models import router as model_router
from ...models.clients import get_client

_SYSTEM = """You are a senior software engineer. Given an issue and repository
context, produce a fix.

Output structure (markdown):

## Analysis
<2–4 sentences explaining the root cause>

## Proposed Patch
```diff
<unified diff against the named files>
```

## Test Plan
- <bullet list of how a reviewer can verify the fix>

Hard rules:
- Only include files you would actually change. No speculative refactors.
- Diff must be a valid unified diff (`---`/`+++`/`@@` headers).
- If you don't have enough context, say so in Analysis and stop — do not invent.
"""


def run(*, task_id: str, title: str, payload: dict[str, Any],
        subtask_key: str, complexity: str, prior_critique: dict[str, Any] | None = None,
        prior_content: str | None = None) -> str:
    route = model_router.route(
        "refine" if prior_content else "execute",
        "code",
        complexity,  # type: ignore[arg-type]
    )
    client = get_client(route.provider)

    user_parts = [f"Issue: {title}", "", "Context:",
                  json.dumps(payload, ensure_ascii=False, indent=2)]
    if prior_content and prior_critique:
        user_parts += ["", "Prior patch:", prior_content, "",
                       "Critique:", json.dumps(prior_critique, ensure_ascii=False, indent=2)]
    user = "\n".join(user_parts)

    resp = client.call(
        model=route.model, system=_SYSTEM, user=user,
        max_tokens=route.max_tokens, temperature=0.1,
        stage="refine" if prior_content else "execute",
        task_id=task_id,
    )
    return resp.text.strip()
