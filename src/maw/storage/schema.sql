CREATE TABLE IF NOT EXISTS tasks (
  id              TEXT PRIMARY KEY,
  source          TEXT NOT NULL,            -- algora | github | upwork | manual ...
  external_id     TEXT,                     -- id on the source platform
  title           TEXT NOT NULL,
  payload_json    TEXT NOT NULL,            -- raw scraped fields
  reward_usd      REAL,
  deadline        TEXT,                     -- ISO8601
  category        TEXT,                     -- code | content | data | research | ...
  state           TEXT NOT NULL,            -- see orchestrator/state.py TaskState
  triage_json     TEXT,                     -- output of Triager
  ship_ready      INTEGER DEFAULT 0,        -- 0/1 — passed senior review
  human_decision  TEXT,                     -- approve | reject | NULL
  created_at      TEXT NOT NULL DEFAULT (datetime('now')),
  updated_at      TEXT NOT NULL DEFAULT (datetime('now')),
  UNIQUE(source, external_id)
);

CREATE TABLE IF NOT EXISTS artifacts (
  id          TEXT PRIMARY KEY,
  task_id     TEXT NOT NULL REFERENCES tasks(id) ON DELETE CASCADE,
  subtask_key TEXT NOT NULL,                -- e.g. "main" or "section_intro"
  version     INTEGER NOT NULL DEFAULT 1,
  content     TEXT NOT NULL,                -- the produced artifact (code/text/json)
  produced_by TEXT NOT NULL,                -- model id that produced it
  created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS reviews (
  id             TEXT PRIMARY KEY,
  artifact_id    TEXT NOT NULL REFERENCES artifacts(id) ON DELETE CASCADE,
  reviewer_role  TEXT NOT NULL,             -- critic | senior
  reviewer_model TEXT NOT NULL,
  verdict        TEXT NOT NULL,             -- pass | revise | fail
  issues_json    TEXT NOT NULL,             -- [{severity, message, suggested_fix}, ...]
  created_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS llm_calls (
  id             TEXT PRIMARY KEY,
  task_id        TEXT REFERENCES tasks(id) ON DELETE SET NULL,
  stage          TEXT NOT NULL,             -- discovery|triage|execute|critique|refine|senior
  provider       TEXT NOT NULL,             -- anthropic|openai|google|local
  model          TEXT NOT NULL,
  input_tokens   INTEGER NOT NULL DEFAULT 0,
  output_tokens  INTEGER NOT NULL DEFAULT 0,
  cached_tokens  INTEGER NOT NULL DEFAULT 0,
  cost_usd       REAL NOT NULL DEFAULT 0,
  latency_ms     INTEGER NOT NULL DEFAULT 0,
  created_at     TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_tasks_state ON tasks(state);
CREATE INDEX IF NOT EXISTS idx_artifacts_task ON artifacts(task_id);
CREATE INDEX IF NOT EXISTS idx_reviews_artifact ON reviews(artifact_id);
CREATE INDEX IF NOT EXISTS idx_llm_calls_task ON llm_calls(task_id);
