"""Model routing: pick provider + model for a given (stage, category, complexity).

The routing table here is the rules-only baseline described in the plan.
Swap in an LLM-based router by replacing `route()` with a Haiku-classified one.
"""
from __future__ import annotations

from dataclasses import dataclass
from typing import Literal

Stage = Literal["triage", "execute", "critique", "refine", "senior"]
Category = Literal["code", "content", "data", "research", "unknown"]
Complexity = Literal["simple", "medium", "complex"]


@dataclass(frozen=True)
class Route:
    provider: str
    model: str
    max_tokens: int = 2048
    temperature: float = 0.2


# (stage, category, complexity) -> Route
# The matrix mirrors the cost table in the approved plan.
_TABLE: dict[tuple[Stage, Category, Complexity], Route] = {
    # ---------- TRIAGE: always cheap-ish, but smart enough to plan ----------
    ("triage", "code",     "simple"):  Route("anthropic", "claude-haiku-4-5", 1024),
    ("triage", "code",     "medium"):  Route("anthropic", "claude-sonnet-4-6", 1024),
    ("triage", "code",     "complex"): Route("anthropic", "claude-sonnet-4-6", 1500),
    ("triage", "content",  "simple"):  Route("anthropic", "claude-haiku-4-5", 1024),
    ("triage", "content",  "medium"):  Route("anthropic", "claude-sonnet-4-6", 1024),
    ("triage", "content",  "complex"): Route("anthropic", "claude-sonnet-4-6", 1500),
    ("triage", "data",     "simple"):  Route("anthropic", "claude-haiku-4-5", 1024),
    ("triage", "data",     "medium"):  Route("anthropic", "claude-haiku-4-5", 1024),
    ("triage", "data",     "complex"): Route("anthropic", "claude-sonnet-4-6", 1500),
    ("triage", "research", "simple"):  Route("anthropic", "claude-sonnet-4-6", 1024),
    ("triage", "research", "medium"):  Route("anthropic", "claude-sonnet-4-6", 1500),
    ("triage", "research", "complex"): Route("anthropic", "claude-sonnet-4-6", 2000),

    # ---------- EXECUTE ----------
    ("execute", "code",     "simple"):  Route("anthropic", "claude-haiku-4-5", 2048),
    ("execute", "code",     "medium"):  Route("anthropic", "claude-sonnet-4-6", 4096),
    ("execute", "code",     "complex"): Route("anthropic", "claude-opus-4-7", 8192),
    ("execute", "content",  "simple"):  Route("google", "gemini-3.5-flash", 4096),
    ("execute", "content",  "medium"):  Route("google", "gemini-3.5-flash", 4096),
    ("execute", "content",  "complex"): Route("anthropic", "claude-sonnet-4-6", 4096),
    ("execute", "data",     "simple"):  Route("anthropic", "claude-haiku-4-5", 2048),
    ("execute", "data",     "medium"):  Route("anthropic", "claude-haiku-4-5", 2048),
    ("execute", "data",     "complex"): Route("anthropic", "claude-sonnet-4-6", 4096),
    ("execute", "research", "simple"):  Route("anthropic", "claude-sonnet-4-6", 4096),
    ("execute", "research", "medium"):  Route("anthropic", "claude-sonnet-4-6", 6000),
    ("execute", "research", "complex"): Route("anthropic", "claude-opus-4-7", 8192),

    # ---------- CRITIQUE: must be cross-family to avoid same-source blind spots ----------
    ("critique", "code",     "simple"):  Route("anthropic", "claude-sonnet-4-6", 2048),
    ("critique", "code",     "medium"):  Route("openai", "gpt-5.5", 2048),
    ("critique", "code",     "complex"): Route("openai", "gpt-5.5", 4096),
    ("critique", "content",  "simple"):  Route("anthropic", "claude-sonnet-4-6", 2048),
    ("critique", "content",  "medium"):  Route("anthropic", "claude-sonnet-4-6", 2048),
    ("critique", "content",  "complex"): Route("openai", "gpt-5.5", 2048),
    ("critique", "data",     "simple"):  Route("anthropic", "claude-haiku-4-5", 1024),
    ("critique", "data",     "medium"):  Route("anthropic", "claude-haiku-4-5", 2048),
    ("critique", "data",     "complex"): Route("anthropic", "claude-sonnet-4-6", 2048),
    ("critique", "research", "simple"):  Route("openai", "gpt-5.5", 2048),
    ("critique", "research", "medium"):  Route("openai", "gpt-5.5", 2048),
    ("critique", "research", "complex"): Route("openai", "gpt-5.5", 4096),

    # ---------- REFINE: same family as execute to save context-switch overhead ----------
    ("refine", "code",     "simple"):  Route("anthropic", "claude-haiku-4-5", 2048),
    ("refine", "code",     "medium"):  Route("anthropic", "claude-sonnet-4-6", 4096),
    ("refine", "code",     "complex"): Route("anthropic", "claude-sonnet-4-6", 8192),
    ("refine", "content",  "simple"):  Route("google", "gemini-3.5-flash", 4096),
    ("refine", "content",  "medium"):  Route("anthropic", "claude-sonnet-4-6", 4096),
    ("refine", "content",  "complex"): Route("anthropic", "claude-sonnet-4-6", 4096),
    ("refine", "data",     "simple"):  Route("anthropic", "claude-haiku-4-5", 2048),
    ("refine", "data",     "medium"):  Route("anthropic", "claude-haiku-4-5", 2048),
    ("refine", "data",     "complex"): Route("anthropic", "claude-sonnet-4-6", 4096),
    ("refine", "research", "simple"):  Route("anthropic", "claude-sonnet-4-6", 4096),
    ("refine", "research", "medium"):  Route("anthropic", "claude-sonnet-4-6", 6000),
    ("refine", "research", "complex"): Route("anthropic", "claude-sonnet-4-6", 8000),

    # ---------- SENIOR: top-tier final check, regardless of category ----------
    ("senior", "code",     "simple"):  Route("anthropic", "claude-sonnet-4-6", 2048),
    ("senior", "code",     "medium"):  Route("anthropic", "claude-opus-4-7", 4096),
    ("senior", "code",     "complex"): Route("anthropic", "claude-opus-4-7", 4096),
    ("senior", "content",  "simple"):  Route("anthropic", "claude-sonnet-4-6", 2048),
    ("senior", "content",  "medium"):  Route("anthropic", "claude-opus-4-7", 2048),
    ("senior", "content",  "complex"): Route("anthropic", "claude-opus-4-7", 4096),
    ("senior", "data",     "simple"):  Route("anthropic", "claude-haiku-4-5", 1024),
    ("senior", "data",     "medium"):  Route("anthropic", "claude-sonnet-4-6", 2048),
    ("senior", "data",     "complex"): Route("anthropic", "claude-opus-4-7", 2048),
    ("senior", "research", "simple"):  Route("anthropic", "claude-sonnet-4-6", 2048),
    ("senior", "research", "medium"):  Route("anthropic", "claude-opus-4-7", 4096),
    ("senior", "research", "complex"): Route("anthropic", "claude-opus-4-7", 4096),
}


def route(stage: Stage, category: Category, complexity: Complexity = "medium") -> Route:
    key = (stage, category, complexity)
    if key in _TABLE:
        return _TABLE[key]
    # Sensible fallback: Sonnet handles almost anything reasonably.
    return Route("anthropic", "claude-sonnet-4-6", 2048)


def fallback() -> Route:
    return Route("anthropic", "claude-sonnet-4-6", 2048)
