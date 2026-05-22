"""Base scraper interface — all sources return a normalized ScrapedTask."""
from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Protocol


@dataclass
class ScrapedTask:
    source: str
    external_id: str | None
    title: str
    payload: dict[str, Any]
    reward_usd: float | None = None
    deadline: str | None = None


class Scraper(Protocol):
    name: str

    def fetch(self, *, limit: int = 20) -> Iterable[ScrapedTask]: ...
