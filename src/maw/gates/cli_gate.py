"""Stage 6.5: Human approval gate — CLI variant.

Used by the demo and as a fallback when Telegram isn't configured.
Reads from stdin; in non-TTY contexts the env var MAW_AUTO_APPROVE
("approve" / "reject") short-circuits the prompt.
"""
from __future__ import annotations

import os
import sys
from typing import Any

from rich.console import Console
from rich.panel import Panel
from rich.table import Table

_console = Console()


def ask(*, task_id: str, title: str, senior: dict[str, Any],
        artifact_preview: str) -> str:
    auto = os.getenv("MAW_AUTO_APPROVE")
    if auto in {"approve", "reject"}:
        _console.print(f"[yellow]MAW_AUTO_APPROVE={auto} — skipping prompt[/yellow]")
        return auto

    table = Table.grid(padding=(0, 1))
    table.add_row("[bold]Task:[/bold]", title)
    table.add_row("[bold]ID:[/bold]", task_id)
    table.add_row("[bold]Senior approve:[/bold]", str(senior.get("approve")))
    table.add_row("[bold]Ship ready:[/bold]", str(senior.get("ship_ready")))
    table.add_row("[bold]Confidence:[/bold]", str(senior.get("confidence")))
    table.add_row("[bold]Notes:[/bold]", str(senior.get("notes", "")))

    _console.print(Panel(table, title="Human Approval Required", border_style="cyan"))
    _console.print(Panel(artifact_preview or "(empty)",
                          title="Artifact preview (first 1200 chars)",
                          border_style="white"))

    if not sys.stdin.isatty():
        _console.print("[yellow]non-interactive stdin — defaulting to reject[/yellow]")
        return "reject"

    while True:
        ans = input("Approve & submit? [y/n] ").strip().lower()
        if ans in {"y", "yes"}:
            return "approve"
        if ans in {"n", "no"}:
            return "reject"
