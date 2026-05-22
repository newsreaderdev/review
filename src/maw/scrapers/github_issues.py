"""GitHub Issues scraper — public issues, filtered by label (e.g. 'good first issue', 'bounty')."""
from __future__ import annotations

import os
from typing import Iterable

import httpx

from .base import ScrapedTask


class GitHubIssuesScraper:
    name = "github"

    def __init__(self, *, repos: list[str], label: str | None = None,
                 timeout: float = 15.0) -> None:
        self._repos = repos          # ["owner/repo", ...]
        self._label = label
        token = os.getenv("GITHUB_TOKEN")
        headers = {"Accept": "application/vnd.github+json"}
        if token:
            headers["Authorization"] = f"Bearer {token}"
        self._client = httpx.Client(timeout=timeout, headers=headers,
                                    follow_redirects=True)

    def fetch(self, *, limit: int = 20) -> Iterable[ScrapedTask]:
        for repo in self._repos:
            params = {"state": "open", "per_page": limit}
            if self._label:
                params["labels"] = self._label
            try:
                r = self._client.get(f"https://api.github.com/repos/{repo}/issues",
                                     params=params)
                r.raise_for_status()
                rows = r.json()
            except Exception as e:
                yield ScrapedTask(
                    source=self.name, external_id=f"{repo}-error",
                    title=f"[scraper-error] {type(e).__name__}: {e}",
                    payload={"error": str(e), "repo": repo},
                )
                continue
            for row in rows:
                if "pull_request" in row:
                    continue  # the issues endpoint also returns PRs
                yield ScrapedTask(
                    source=self.name,
                    external_id=f"{repo}#{row['number']}",
                    title=row.get("title") or "(untitled)",
                    payload={
                        "repo": repo,
                        "number": row["number"],
                        "url": row.get("html_url"),
                        "body": row.get("body") or "",
                        "labels": [l["name"] for l in row.get("labels", [])],
                    },
                )
