"""Smoke tests — must run without any API keys.

Uses MAW_FORCE_STUB=1 to make every LLM call return a deterministic stub.
"""
from __future__ import annotations

import os
import tempfile
from pathlib import Path


def setup_module(module):  # noqa: D401
    os.environ["MAW_FORCE_STUB"] = "1"
    os.environ["MAW_AUTO_APPROVE"] = "approve"
    # Each test gets a fresh sqlite file.
    tmp = tempfile.NamedTemporaryFile(suffix=".sqlite3", delete=False)
    tmp.close()
    os.environ["MAW_DB_PATH"] = tmp.name
    # Re-import config so the new env vars take effect.
    import importlib
    import maw.config
    importlib.reload(maw.config)
    from maw.storage import db
    importlib.reload(db)
    db.init_db()


def test_router_table_covers_all_stages():
    from maw.models import router

    stages = ["triage", "execute", "critique", "refine", "senior"]
    categories = ["code", "content", "data", "research"]
    complexities = ["simple", "medium", "complex"]
    for s in stages:
        for c in categories:
            for x in complexities:
                r = router.route(s, c, x)  # type: ignore[arg-type]
                assert r.provider and r.model
                assert r.max_tokens > 0


def test_stub_client_logs_to_db():
    from maw.models.clients import get_client
    from maw.storage import db

    db.init_db()
    tid = db.upsert_task(
        task_id=None, source="manual", external_id="stub-1",
        title="t", payload={}, reward_usd=None, deadline=None, state="DISCOVERED",
    )
    client = get_client("anthropic")  # falls back to stub via MAW_FORCE_STUB
    resp = client.call(
        model="claude-sonnet-4-6", system="sys", user="hi",
        stage="execute", task_id=tid,
    )
    assert resp.text
    # cost should be 0 with stub
    assert db.task_cost_so_far(tid) == 0.0


def test_graph_end_to_end_with_stub():
    """Verify the LangGraph compiles and runs to a terminal state."""
    from maw.orchestrator.graph import build_graph
    from maw.storage import db

    db.init_db()
    tid = db.upsert_task(
        task_id=None, source="manual", external_id="e2e-1",
        title="Test research brief",
        payload={"deliverable": "list of things", "depth": "shallow"},
        reward_usd=100.0, deadline=None, state="DISCOVERED",
    )
    graph = build_graph()
    final = graph.invoke({
        "task_id": tid,
        "source": "manual",
        "external_id": "e2e-1",
        "title": "Test research brief",
        "payload": {"deliverable": "list of things", "depth": "shallow"},
        "reward_usd": 100.0,
        "deadline": None,
    })
    # Stubs return realistic responses at each stage, so the happy path
    # should reach SUBMITTED.
    assert final.get("final_state") == "SUBMITTED"
    assert final.get("category") == "research"
    assert final.get("artifact_content"), "an artifact should be produced"
    assert final.get("senior", {}).get("approve") is True
