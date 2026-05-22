"""Worker dispatch by task category."""
from __future__ import annotations

from typing import Any, Callable

from . import code_worker, content_worker, data_worker, research_worker


_WORKERS: dict[str, Callable[..., Any]] = {
    "code":     code_worker.run,
    "content":  content_worker.run,
    "data":     data_worker.run,
    "research": research_worker.run,
}


def dispatch(category: str):
    if category not in _WORKERS:
        # research is the most general fallback — handles "describe / produce" tasks.
        return research_worker.run
    return _WORKERS[category]
