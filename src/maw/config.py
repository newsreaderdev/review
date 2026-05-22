from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _bool(v: str | None, default: bool = False) -> bool:
    if v is None:
        return default
    return v.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    anthropic_api_key: str | None
    openai_api_key: str | None
    google_api_key: str | None
    db_path: Path
    max_refine_rounds: int
    per_task_budget_usd: float
    enable_prompt_cache: bool
    human_gate: str
    telegram_bot_token: str | None
    telegram_chat_id: str | None


def load() -> Settings:
    return Settings(
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        google_api_key=os.getenv("GOOGLE_API_KEY") or None,
        db_path=Path(os.getenv("MAW_DB_PATH", "./maw.sqlite3")),
        max_refine_rounds=int(os.getenv("MAW_MAX_REFINE_ROUNDS", "3")),
        per_task_budget_usd=float(os.getenv("MAW_PER_TASK_BUDGET_USD", "1.00")),
        enable_prompt_cache=_bool(os.getenv("MAW_ENABLE_PROMPT_CACHE"), True),
        human_gate=os.getenv("MAW_HUMAN_GATE", "cli"),
        telegram_bot_token=os.getenv("TELEGRAM_BOT_TOKEN") or None,
        telegram_chat_id=os.getenv("TELEGRAM_CHAT_ID") or None,
    )


SETTINGS = load()
