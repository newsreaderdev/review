from __future__ import annotations

from enum import Enum
from typing import Any, TypedDict


class TaskState(str, Enum):
    DISCOVERED    = "DISCOVERED"
    TRIAGED       = "TRIAGED"
    IN_PROGRESS   = "IN_PROGRESS"
    REVIEWING     = "REVIEWING"
    REFINING      = "REFINING"
    SENIOR_REVIEW = "SENIOR_REVIEW"
    PENDING_HUMAN = "PENDING_HUMAN"
    SUBMITTED     = "SUBMITTED"
    PAID          = "PAID"
    REJECTED      = "REJECTED"
    BUDGET_EXCEEDED = "BUDGET_EXCEEDED"


class WorkflowState(TypedDict, total=False):
    """The single LangGraph state object that flows through every node.

    Fields are deliberately flat — easier to inspect in the checkpointer DB
    and easier to serialize than nested objects.
    """
    # --- identity ---
    task_id: str

    # --- discovery payload (set by scraper/loader) ---
    source: str
    external_id: str | None
    title: str
    payload: dict[str, Any]
    reward_usd: float | None
    deadline: str | None

    # --- triage output ---
    category: str            # code | content | data | research
    complexity: str          # simple | medium | complex
    triage: dict[str, Any]   # {subtasks: [...], rationale: ...}

    # --- execution / review / refinement ---
    artifact_id: str | None
    artifact_content: str
    refine_round: int
    critique: dict[str, Any]   # {verdict, issues:[]}
    senior: dict[str, Any]     # {approve, notes, ship_ready}

    # --- human gate ---
    human_decision: str | None     # approve | reject

    # --- terminal ---
    final_state: str
    error: str | None
