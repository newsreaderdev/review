from __future__ import annotations

import json
import sqlite3
import uuid
from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator

from ..config import SETTINGS

SCHEMA_PATH = Path(__file__).parent / "schema.sql"


def _connect(db_path: Path | None = None) -> sqlite3.Connection:
    conn = sqlite3.connect(db_path or SETTINGS.db_path)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db(db_path: Path | None = None) -> None:
    with _connect(db_path) as conn:
        conn.executescript(SCHEMA_PATH.read_text(encoding="utf-8"))


@contextmanager
def session(db_path: Path | None = None) -> Iterator[sqlite3.Connection]:
    conn = _connect(db_path)
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()


def new_id() -> str:
    return uuid.uuid4().hex


def upsert_task(
    *,
    task_id: str | None,
    source: str,
    external_id: str | None,
    title: str,
    payload: dict[str, Any],
    reward_usd: float | None,
    deadline: str | None,
    state: str,
) -> str:
    task_id = task_id or new_id()
    with session() as conn:
        conn.execute(
            """
            INSERT INTO tasks (id, source, external_id, title, payload_json,
                               reward_usd, deadline, state)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT(source, external_id) DO UPDATE SET
                title=excluded.title,
                payload_json=excluded.payload_json,
                reward_usd=excluded.reward_usd,
                deadline=excluded.deadline,
                updated_at=datetime('now')
            """,
            (task_id, source, external_id, title, json.dumps(payload),
             reward_usd, deadline, state),
        )
    return task_id


def set_task_state(task_id: str, state: str) -> None:
    with session() as conn:
        conn.execute(
            "UPDATE tasks SET state=?, updated_at=datetime('now') WHERE id=?",
            (state, task_id),
        )


def set_triage(task_id: str, category: str, triage: dict[str, Any]) -> None:
    with session() as conn:
        conn.execute(
            "UPDATE tasks SET category=?, triage_json=?, updated_at=datetime('now') WHERE id=?",
            (category, json.dumps(triage), task_id),
        )


def insert_artifact(
    *, task_id: str, subtask_key: str, version: int, content: str, produced_by: str
) -> str:
    aid = new_id()
    with session() as conn:
        conn.execute(
            """
            INSERT INTO artifacts (id, task_id, subtask_key, version, content, produced_by)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (aid, task_id, subtask_key, version, content, produced_by),
        )
    return aid


def insert_review(
    *,
    artifact_id: str,
    reviewer_role: str,
    reviewer_model: str,
    verdict: str,
    issues: list[dict[str, Any]],
) -> str:
    rid = new_id()
    with session() as conn:
        conn.execute(
            """
            INSERT INTO reviews (id, artifact_id, reviewer_role, reviewer_model,
                                 verdict, issues_json)
            VALUES (?, ?, ?, ?, ?, ?)
            """,
            (rid, artifact_id, reviewer_role, reviewer_model, verdict, json.dumps(issues)),
        )
    return rid


def log_llm_call(
    *,
    task_id: str | None,
    stage: str,
    provider: str,
    model: str,
    input_tokens: int,
    output_tokens: int,
    cached_tokens: int,
    cost_usd: float,
    latency_ms: int,
) -> None:
    with session() as conn:
        conn.execute(
            """
            INSERT INTO llm_calls (id, task_id, stage, provider, model,
                                   input_tokens, output_tokens, cached_tokens,
                                   cost_usd, latency_ms)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (new_id(), task_id, stage, provider, model,
             input_tokens, output_tokens, cached_tokens, cost_usd, latency_ms),
        )


def task_cost_so_far(task_id: str) -> float:
    with session() as conn:
        row = conn.execute(
            "SELECT COALESCE(SUM(cost_usd), 0) AS c FROM llm_calls WHERE task_id=?",
            (task_id,),
        ).fetchone()
        return float(row["c"])


def get_task(task_id: str) -> dict[str, Any] | None:
    with session() as conn:
        row = conn.execute("SELECT * FROM tasks WHERE id=?", (task_id,)).fetchone()
        return dict(row) if row else None


def set_ship_ready(task_id: str, ship_ready: bool, human_decision: str | None = None) -> None:
    with session() as conn:
        conn.execute(
            """
            UPDATE tasks SET ship_ready=?, human_decision=?, updated_at=datetime('now')
            WHERE id=?
            """,
            (1 if ship_ready else 0, human_decision, task_id),
        )
