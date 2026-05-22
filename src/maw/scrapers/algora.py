"""Algora bounty scraper — uses the public bounty list endpoint.

Docs: https://api.docs.algora.io/bounties

Network access is best-effort. If the endpoint changes, override `_URL`
or replace `fetch` with a Playwright-driven version.
"""
from __future__ import annotations

from typing import Iterable

import httpx

from .base import ScrapedTask

_URL = "https://api.algora.io/bounties"


class AlgoraScraper:
    name = "algora"

    def __init__(self, *, timeout: float = 15.0) -> None:
        self._client = httpx.Client(timeout=timeout, follow_redirects=True)

    def fetch(self, *, limit: int = 20) -> Iterable[ScrapedTask]:
        try:
            r = self._client.get(_URL, params={"limit": limit})
            r.raise_for_status()
            data = r.json()
        except Exception as e:
            # Fail soft — surfaces the issue without crashing the pipeline.
            yield ScrapedTask(
                source=self.name, external_id="error",
                title=f"[scraper-error] {type(e).__name__}: {e}",
                payload={"error": str(e)},
            )
            return

        rows = data if isinstance(data, list) else data.get("data", [])
        for row in rows[:limit]:
            yield ScrapedTask(
                source=self.name,
                external_id=str(row.get("id") or row.get("issue", {}).get("id") or ""),
                title=row.get("title") or row.get("issue", {}).get("title") or "(untitled)",
                payload=row,
                reward_usd=float(row.get("amount_usd") or row.get("reward") or 0) or None,
                deadline=row.get("deadline"),
            )
