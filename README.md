# Multi-Agent Workflow (MAW)

A semi-autonomous, six-stage pipeline that scrapes public tasks, routes them
to different AI models by capability & cost, reviews outputs across model
families, and gates the final delivery on human approval.

> Approved design: `/root/.claude/plans/1-github-claude-ai-ai-ai-ai-ai-ai-ai-ai-kind-wall.md`

## Pipeline

```
Discovery -> Triage -> Execute -> Critique -> Refine* -> Senior Review -> Human Gate -> Submit
                                       ^             |
                                       └─── loop ────┘  (up to MAW_MAX_REFINE_ROUNDS)
```

| Stage | Default model | Why |
|---|---|---|
| Triage    | Claude Sonnet 4.6  | Smart enough to plan, cheap enough to run on every task |
| Execute   | category-dependent (Sonnet / Gemini Flash / Haiku) | Best cost/quality for the work |
| Critique  | **Cross-family** (GPT-5.5 / Gemini) | Avoid same-source blind spots |
| Refine    | Same family as Execute | Save context-switch overhead |
| Senior    | Claude Opus 4.7    | Final ship/no-ship decision |
| Human     | CLI prompt (Telegram coming) | The 3 high-stakes gates |

Full routing table: `src/maw/models/router.py`.

## Quick start

```bash
pip install -e .
cp .env.example .env       # fill in ANTHROPIC_API_KEY (others optional)

# Run the end-to-end demo with real LLMs:
python examples/demo_research.py

# Or run with NO api keys (uses StubClient; verifies wiring):
MAW_FORCE_STUB=1 MAW_AUTO_APPROVE=approve python examples/demo_research.py

# Run smoke tests:
pip install -e '.[dev]'
pytest -q
```

## Layout

```
src/maw/
  config.py              # env + settings
  orchestrator/
    graph.py             # LangGraph state machine (the 6 stages)
    state.py             # WorkflowState + TaskState enum
  agents/
    triager.py           # stage 2
    workers/
      research_worker.py # B2B research / reports (recommended first pipeline)
      code_worker.py     # bounty patches
      content_worker.py  # SEO articles
      data_worker.py     # cleaning / labeling
    critic.py            # stage 4 — cross-family
    senior_reviewer.py   # stage 6 — Opus terminal check
  models/
    clients.py           # unified LLMClient (Anthropic + OpenAI + Google + Stub)
    router.py            # stage × category × complexity -> (provider, model)
  scrapers/
    algora.py            # bounty platform
    github_issues.py     # by repo + label
  storage/
    schema.sql           # tasks / artifacts / reviews / llm_calls
    db.py                # SQLite DAO
  gates/
    cli_gate.py          # human approval via stdin
examples/
  demo_research.py       # full pipeline on a fake "market scan" brief
tests/
  test_smoke.py          # works without API keys
```

## Cost governance

- `MAW_PER_TASK_BUDGET_USD` (default `1.00`) — hard ceiling per task. The
  critique edge terminates the loop and records `BUDGET_EXCEEDED`.
- `MAW_MAX_REFINE_ROUNDS` (default `3`) — actor-critic loop cap.
- `MAW_ENABLE_PROMPT_CACHE` (default `true`) — Anthropic ephemeral cache on
  system prompts; repeats of the same system block read at ~10% the input cost.
- Every LLM call is logged to `llm_calls` with tokens + cost + latency, so
  you can compare "all-Opus" vs the routed baseline:

```sql
SELECT model, COUNT(*) n, SUM(cost_usd) total_cost, AVG(latency_ms) avg_ms
FROM llm_calls GROUP BY model ORDER BY total_cost DESC;
```

## Monetization paths (priority order — see plan §4)

1. **B2B research / lead-list reports** — Fiverr/Upwork $200-$1000/order.
   This repo's `research_worker` is the MVP for it.
2. **Niche SEO content sites** — `content_worker` + WordPress webhook.
3. **B2B SaaS (sell the shovel)** — package this whole repo as a service.

Short-term avoid: direct GitHub bounty hunting — identity & anti-AI-slop
walls erase the margin. Use `github_issues.py` only as a discovery feed
where you choose tasks to claim manually.

## Extending

- **New provider:** add a `BaseClient` subclass to `models/clients.py`, then
  list it in `get_client()` and add prices to `_PRICING`.
- **New worker:** drop a `myworker.py` into `agents/workers/`, then add it to
  the `_WORKERS` dict in `workers/__init__.py`.
- **New scraper:** implement the `Scraper` protocol in `scrapers/base.py`,
  yield `ScrapedTask` objects.
- **New gate:** clone `gates/cli_gate.py` (e.g. `telegram_gate.py`), then
  switch `MAW_HUMAN_GATE` in `.env` and update `orchestrator/graph.py`.
