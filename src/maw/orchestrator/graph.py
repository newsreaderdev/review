"""LangGraph state machine wiring the six-stage pipeline.

Nodes:
    discovery    — task already in DB; this node just loads/normalizes state
    triage       — Triager classifies & decomposes
    execute      — Worker(category) produces v1 artifact
    critique     — Independent (cross-family) critic
    refine_or_promote — branch: if revise/refine -> back to execute; else senior
    senior       — Opus final review
    human_gate   — pause + ask human (cli or telegram)
    finalize     — write terminal state

Edges enforce: max_refine_rounds, per-task budget guard.
"""
from __future__ import annotations

from typing import Any

from langgraph.graph import END, START, StateGraph

from ..agents import critic, senior_reviewer, triager
from ..agents import workers
from ..config import SETTINGS
from ..gates import cli_gate
from ..storage import db
from .state import TaskState, WorkflowState


# -------- node implementations --------

def n_discovery(state: WorkflowState) -> WorkflowState:
    db.set_task_state(state["task_id"], TaskState.DISCOVERED.value)
    return {**state, "refine_round": 0, "error": None}


def n_triage(state: WorkflowState) -> WorkflowState:
    triage = triager.run(
        task_id=state["task_id"],
        title=state["title"],
        payload=state.get("payload", {}),
        reward_usd=state.get("reward_usd"),
    )
    db.set_task_state(state["task_id"], TaskState.TRIAGED.value)
    if not triage.get("accept", False):
        return {**state, "triage": triage,
                "final_state": TaskState.REJECTED.value,
                "error": f"triage rejected: {triage.get('rationale')}"}
    return {
        **state,
        "category": triage.get("category", "research"),
        "complexity": triage.get("complexity", "medium"),
        "triage": triage,
    }


def n_execute(state: WorkflowState) -> WorkflowState:
    category = state.get("category", "research")
    worker = workers.dispatch(category)
    prior_content = state.get("artifact_content") or None
    prior_critique = state.get("critique") if prior_content else None

    artifact = worker(
        task_id=state["task_id"],
        title=state["title"],
        payload=state.get("payload", {}),
        subtask_key="main",
        complexity=state.get("complexity", "medium"),
        prior_critique=prior_critique,
        prior_content=prior_content,
    )

    version = (state.get("refine_round", 0) or 0) + 1
    aid = db.insert_artifact(
        task_id=state["task_id"], subtask_key="main", version=version,
        content=artifact, produced_by=f"{category}_worker",
    )
    db.set_task_state(state["task_id"], TaskState.IN_PROGRESS.value)
    return {**state, "artifact_id": aid, "artifact_content": artifact}


def n_critique(state: WorkflowState) -> WorkflowState:
    review = critic.run(
        task_id=state["task_id"],
        category=state.get("category", "research"),
        complexity=state.get("complexity", "medium"),
        title=state["title"],
        brief=state.get("payload", {}),
        artifact=state.get("artifact_content", ""),
    )
    db.insert_review(
        artifact_id=state["artifact_id"] or "",
        reviewer_role="critic",
        reviewer_model=review.get("_reviewer_model", "?"),
        verdict=review.get("verdict", "revise"),
        issues=review.get("issues", []),
    )
    db.set_task_state(state["task_id"], TaskState.REVIEWING.value)
    return {**state, "critique": review}


def _budget_ok(task_id: str) -> bool:
    return db.task_cost_so_far(task_id) < SETTINGS.per_task_budget_usd


def edge_after_critique(state: WorkflowState) -> str:
    if not _budget_ok(state["task_id"]):
        return "finalize_budget"
    verdict = state.get("critique", {}).get("verdict", "revise")
    if verdict == "pass":
        return "senior"
    if verdict == "fail":
        return "finalize_reject"
    # revise
    if state.get("refine_round", 0) >= SETTINGS.max_refine_rounds:
        return "senior"  # let senior make the call on a stuck artifact
    return "refine"


def n_refine(state: WorkflowState) -> WorkflowState:
    db.set_task_state(state["task_id"], TaskState.REFINING.value)
    return {**state, "refine_round": (state.get("refine_round", 0) or 0) + 1}


def n_senior(state: WorkflowState) -> WorkflowState:
    senior = senior_reviewer.run(
        task_id=state["task_id"],
        category=state.get("category", "research"),
        complexity=state.get("complexity", "medium"),
        title=state["title"],
        brief=state.get("payload", {}),
        artifact=state.get("artifact_content", ""),
        prior_critiques=[state.get("critique", {})],
    )
    db.insert_review(
        artifact_id=state["artifact_id"] or "",
        reviewer_role="senior",
        reviewer_model=senior.get("_reviewer_model", "?"),
        verdict="pass" if senior.get("approve") else "revise",
        issues=senior.get("must_fix", []),
    )
    db.set_task_state(state["task_id"], TaskState.SENIOR_REVIEW.value)
    db.set_ship_ready(state["task_id"], bool(senior.get("ship_ready")))
    return {**state, "senior": senior}


def edge_after_senior(state: WorkflowState) -> str:
    if not state.get("senior", {}).get("approve"):
        return "finalize_reject"
    return "human_gate"


def n_human_gate(state: WorkflowState) -> WorkflowState:
    db.set_task_state(state["task_id"], TaskState.PENDING_HUMAN.value)
    decision = cli_gate.ask(
        task_id=state["task_id"],
        title=state["title"],
        senior=state.get("senior", {}),
        artifact_preview=state.get("artifact_content", "")[:1200],
    )
    return {**state, "human_decision": decision}


def edge_after_human(state: WorkflowState) -> str:
    return "finalize_submit" if state.get("human_decision") == "approve" else "finalize_reject"


def n_finalize_submit(state: WorkflowState) -> WorkflowState:
    db.set_task_state(state["task_id"], TaskState.SUBMITTED.value)
    db.set_ship_ready(state["task_id"], True, human_decision="approve")
    return {**state, "final_state": TaskState.SUBMITTED.value}


def n_finalize_reject(state: WorkflowState) -> WorkflowState:
    db.set_task_state(state["task_id"], TaskState.REJECTED.value)
    db.set_ship_ready(state["task_id"], False,
                       human_decision=state.get("human_decision") or "reject")
    return {**state, "final_state": TaskState.REJECTED.value}


def n_finalize_budget(state: WorkflowState) -> WorkflowState:
    db.set_task_state(state["task_id"], TaskState.BUDGET_EXCEEDED.value)
    return {**state, "final_state": TaskState.BUDGET_EXCEEDED.value,
            "error": "per-task budget exceeded"}


# -------- graph assembly --------

def build_graph() -> Any:
    g = StateGraph(WorkflowState)

    g.add_node("discovery",        n_discovery)
    g.add_node("triage",           n_triage)
    g.add_node("execute",          n_execute)
    g.add_node("critique",         n_critique)
    g.add_node("refine",           n_refine)
    g.add_node("senior",           n_senior)
    g.add_node("human_gate",       n_human_gate)
    g.add_node("finalize_submit",  n_finalize_submit)
    g.add_node("finalize_reject",  n_finalize_reject)
    g.add_node("finalize_budget",  n_finalize_budget)

    g.add_edge(START, "discovery")
    g.add_edge("discovery", "triage")

    # Triage either rejects or proceeds
    g.add_conditional_edges(
        "triage",
        lambda s: "finalize_reject" if s.get("final_state") == TaskState.REJECTED.value else "execute",
        {"finalize_reject": "finalize_reject", "execute": "execute"},
    )

    g.add_edge("execute", "critique")

    g.add_conditional_edges(
        "critique",
        edge_after_critique,
        {
            "senior":           "senior",
            "refine":           "refine",
            "finalize_reject":  "finalize_reject",
            "finalize_budget":  "finalize_budget",
        },
    )
    g.add_edge("refine", "execute")  # the actor-critic loop

    g.add_conditional_edges(
        "senior",
        edge_after_senior,
        {"human_gate": "human_gate", "finalize_reject": "finalize_reject"},
    )

    g.add_conditional_edges(
        "human_gate",
        edge_after_human,
        {"finalize_submit": "finalize_submit", "finalize_reject": "finalize_reject"},
    )

    g.add_edge("finalize_submit",  END)
    g.add_edge("finalize_reject",  END)
    g.add_edge("finalize_budget",  END)

    return g.compile()
