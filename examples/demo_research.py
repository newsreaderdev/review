"""End-to-end demo: a fake B2B research brief flows through all six stages.

Run:
    pip install -e .
    cp .env.example .env  # fill in ANTHROPIC_API_KEY
    python examples/demo_research.py

To run WITHOUT any API keys (uses the StubClient — verifies wiring only):
    MAW_FORCE_STUB=1 MAW_AUTO_APPROVE=approve python examples/demo_research.py
"""
from __future__ import annotations

import json

from rich.console import Console
from rich.table import Table

from maw.orchestrator.graph import build_graph
from maw.orchestrator.state import WorkflowState
from maw.storage import db


CONSOLE = Console()


SAMPLE_BRIEF = {
    "client": "Acme Coffee Co",
    "deliverable": "Market scan: top 10 specialty coffee subscription services in the US",
    "depth": "medium",
    "must_include": [
        "pricing tiers",
        "shipping cadence",
        "differentiation",
        "approximate subscriber count if public",
    ],
    "format": "markdown report 800-1200 words",
}


def main() -> None:
    db.init_db()

    task_id = db.upsert_task(
        task_id=None,
        source="manual",
        external_id="demo-001",
        title="Market scan: US specialty coffee subscription services",
        payload=SAMPLE_BRIEF,
        reward_usd=350.0,
        deadline=None,
        state="DISCOVERED",
    )
    CONSOLE.rule(f"Starting task {task_id}")

    initial: WorkflowState = {
        "task_id": task_id,
        "source": "manual",
        "external_id": "demo-001",
        "title": "Market scan: US specialty coffee subscription services",
        "payload": SAMPLE_BRIEF,
        "reward_usd": 350.0,
        "deadline": None,
    }

    graph = build_graph()
    final = graph.invoke(initial)

    CONSOLE.rule("Final State")
    summary = Table(title="Run Summary")
    summary.add_column("field"); summary.add_column("value")
    summary.add_row("task_id", task_id)
    summary.add_row("final_state", str(final.get("final_state")))
    summary.add_row("refine_round", str(final.get("refine_round")))
    summary.add_row("category", str(final.get("category")))
    summary.add_row("complexity", str(final.get("complexity")))
    summary.add_row("cost_usd_so_far", f"{db.task_cost_so_far(task_id):.4f}")
    CONSOLE.print(summary)

    if final.get("senior"):
        CONSOLE.print("\n[bold]Senior verdict:[/bold]")
        CONSOLE.print(json.dumps(final["senior"], indent=2, ensure_ascii=False))

    if final.get("artifact_content"):
        CONSOLE.rule("Artifact (first 1500 chars)")
        CONSOLE.print(final["artifact_content"][:1500])


if __name__ == "__main__":
    main()
