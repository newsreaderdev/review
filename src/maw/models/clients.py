"""Unified LLM client.

All providers share the same `LLMClient.call(...)` surface so the rest of the
codebase never imports a vendor SDK directly. Add a new provider by writing
one subclass of `BaseClient` and registering it in `_CLIENT_REGISTRY`.

Pricing is kept in `_PRICING` (USD per 1M tokens) — update when models change.
"""
from __future__ import annotations

import os
import time
from dataclasses import dataclass, field
from typing import Any

from ..config import SETTINGS
from ..storage import db


@dataclass
class LLMResponse:
    text: str
    provider: str
    model: str
    input_tokens: int
    output_tokens: int
    cached_tokens: int
    cost_usd: float
    latency_ms: int
    raw: Any = field(default=None, repr=False)


# USD per 1M tokens — input / output / cached-read. Approximate 2026 figures;
# update from provider pricing pages as needed.
_PRICING: dict[str, tuple[float, float, float]] = {
    # Anthropic
    "claude-opus-4-7":        (15.00, 75.00, 1.50),
    "claude-sonnet-4-6":      ( 3.00, 15.00, 0.30),
    "claude-haiku-4-5":       ( 0.25,  1.25, 0.03),
    "claude-haiku-4-5-20251001": (0.25, 1.25, 0.03),
    # OpenAI (placeholders — verify before production)
    "gpt-5.5":                ( 2.50, 10.00, 0.25),
    "gpt-5":                  ( 2.50, 10.00, 0.25),
    # Google
    "gemini-2.5-pro":         ( 1.25,  5.00, 0.10),
    "gemini-3.5-flash":       ( 0.10,  0.40, 0.01),
    # Local — assumed free at inference (you pay GPU time elsewhere)
    "qwen-2.5-32b":           ( 0.00,  0.00, 0.00),
    "deepseek-v4":            ( 0.00,  0.00, 0.00),
}


def _cost(model: str, in_tok: int, out_tok: int, cached_tok: int) -> float:
    inp_p, out_p, cache_p = _PRICING.get(model, (0.0, 0.0, 0.0))
    billable_in = max(in_tok - cached_tok, 0)
    return (
        billable_in * inp_p / 1_000_000
        + out_tok * out_p / 1_000_000
        + cached_tok * cache_p / 1_000_000
    )


class BaseClient:
    provider: str = "base"

    def call(
        self,
        *,
        model: str,
        system: str,
        user: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
        stage: str = "execute",
        task_id: str | None = None,
        cache_system: bool = True,
    ) -> LLMResponse:
        raise NotImplementedError


class AnthropicClient(BaseClient):
    provider = "anthropic"

    def __init__(self) -> None:
        from anthropic import Anthropic

        if not SETTINGS.anthropic_api_key:
            raise RuntimeError("ANTHROPIC_API_KEY not set")
        self._sdk = Anthropic(api_key=SETTINGS.anthropic_api_key)

    def call(
        self,
        *,
        model: str,
        system: str,
        user: str,
        max_tokens: int = 2048,
        temperature: float = 0.2,
        stage: str = "execute",
        task_id: str | None = None,
        cache_system: bool = True,
    ) -> LLMResponse:
        t0 = time.time()
        # Anthropic prompt caching via cache_control on the system block.
        if SETTINGS.enable_prompt_cache and cache_system and system:
            system_param: Any = [
                {"type": "text", "text": system,
                 "cache_control": {"type": "ephemeral"}}
            ]
        else:
            system_param = system or ""
        resp = self._sdk.messages.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            system=system_param,
            messages=[{"role": "user", "content": user}],
        )
        latency = int((time.time() - t0) * 1000)
        text = "".join(b.text for b in resp.content if getattr(b, "type", "") == "text")
        u = resp.usage
        in_tok = int(getattr(u, "input_tokens", 0))
        out_tok = int(getattr(u, "output_tokens", 0))
        cached = int(getattr(u, "cache_read_input_tokens", 0) or 0)
        cost = _cost(model, in_tok, out_tok, cached)
        db.log_llm_call(
            task_id=task_id, stage=stage, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=cached,
            cost_usd=cost, latency_ms=latency,
        )
        return LLMResponse(
            text=text, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=cached,
            cost_usd=cost, latency_ms=latency, raw=resp,
        )


class OpenAIClient(BaseClient):
    provider = "openai"

    def __init__(self) -> None:
        try:
            from openai import OpenAI
        except ImportError as e:
            raise RuntimeError("pip install 'maw[openai]' to use OpenAI") from e
        if not SETTINGS.openai_api_key:
            raise RuntimeError("OPENAI_API_KEY not set")
        self._sdk = OpenAI(api_key=SETTINGS.openai_api_key)

    def call(self, *, model, system, user, max_tokens=2048, temperature=0.2,
             stage="execute", task_id=None, cache_system=True) -> LLMResponse:
        t0 = time.time()
        resp = self._sdk.chat.completions.create(
            model=model,
            max_tokens=max_tokens,
            temperature=temperature,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
        )
        latency = int((time.time() - t0) * 1000)
        text = resp.choices[0].message.content or ""
        u = resp.usage
        in_tok = getattr(u, "prompt_tokens", 0)
        out_tok = getattr(u, "completion_tokens", 0)
        cached = getattr(getattr(u, "prompt_tokens_details", None), "cached_tokens", 0) or 0
        cost = _cost(model, in_tok, out_tok, cached)
        db.log_llm_call(
            task_id=task_id, stage=stage, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=cached,
            cost_usd=cost, latency_ms=latency,
        )
        return LLMResponse(
            text=text, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=cached,
            cost_usd=cost, latency_ms=latency, raw=resp,
        )


class GoogleClient(BaseClient):
    provider = "google"

    def __init__(self) -> None:
        try:
            import google.generativeai as genai
        except ImportError as e:
            raise RuntimeError("pip install 'maw[google]' to use Gemini") from e
        if not SETTINGS.google_api_key:
            raise RuntimeError("GOOGLE_API_KEY not set")
        genai.configure(api_key=SETTINGS.google_api_key)
        self._genai = genai

    def call(self, *, model, system, user, max_tokens=2048, temperature=0.2,
             stage="execute", task_id=None, cache_system=True) -> LLMResponse:
        t0 = time.time()
        gm = self._genai.GenerativeModel(model_name=model, system_instruction=system)
        resp = gm.generate_content(
            user,
            generation_config={"max_output_tokens": max_tokens, "temperature": temperature},
        )
        latency = int((time.time() - t0) * 1000)
        text = resp.text or ""
        um = getattr(resp, "usage_metadata", None)
        in_tok = getattr(um, "prompt_token_count", 0) if um else 0
        out_tok = getattr(um, "candidates_token_count", 0) if um else 0
        cached = getattr(um, "cached_content_token_count", 0) if um else 0
        cost = _cost(model, in_tok, out_tok, cached)
        db.log_llm_call(
            task_id=task_id, stage=stage, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=cached,
            cost_usd=cost, latency_ms=latency,
        )
        return LLMResponse(
            text=text, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=cached,
            cost_usd=cost, latency_ms=latency, raw=resp,
        )


_STUB_RESPONSES: dict[str, str] = {
    "triage": (
        '{"category":"research","complexity":"medium","accept":true,'
        '"rationale":"stub: looks tractable","subtasks":'
        '[{"key":"main","goal":"produce the deliverable","deliverable":"markdown report"}],'
        '"estimated_value_usd":300,"estimated_hours_human":3}'
    ),
    "execute": (
        "# Stub Report\n\n"
        "## Executive Summary\n- This is a stub artifact produced by StubClient.\n"
        "- Wire a real ANTHROPIC_API_KEY to get a substantive output.\n\n"
        "## Methodology\nStub.\n\n## Key Findings\n1. The pipeline wiring is correct.\n"
    ),
    "refine": (
        "# Stub Report (refined)\n\n## Executive Summary\n- Addressed the prior critique.\n"
    ),
    "critique": (
        '{"verdict":"pass","score":85,"issues":[],'
        '"summary":"stub: artifact looks fine"}'
    ),
    "senior": (
        '{"approve":true,"ship_ready":true,"confidence":80,'
        '"notes":"stub: senior approves","must_fix":[]}'
    ),
}


class StubClient(BaseClient):
    """Deterministic mock — used in tests and when no API keys are configured.

    Returns stage-appropriate JSON / markdown so the full pipeline can run
    end-to-end without API keys.
    """
    provider = "stub"

    def call(self, *, model, system, user, max_tokens=2048, temperature=0.2,
             stage="execute", task_id=None, cache_system=True) -> LLMResponse:
        text = _STUB_RESPONSES.get(stage, '{"stub": true, "stage": "' + stage + '"}')
        in_tok, out_tok = len(user) // 4, len(text) // 4
        db.log_llm_call(
            task_id=task_id, stage=stage, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=0,
            cost_usd=0.0, latency_ms=1,
        )
        return LLMResponse(
            text=text, provider=self.provider, model=model,
            input_tokens=in_tok, output_tokens=out_tok, cached_tokens=0,
            cost_usd=0.0, latency_ms=1, raw=None,
        )


_CLIENT_REGISTRY: dict[str, BaseClient] = {}


def get_client(provider: str) -> BaseClient:
    if provider in _CLIENT_REGISTRY:
        return _CLIENT_REGISTRY[provider]
    if os.getenv("MAW_FORCE_STUB"):
        client: BaseClient = StubClient()
    elif provider == "anthropic":
        client = AnthropicClient() if SETTINGS.anthropic_api_key else StubClient()
    elif provider == "openai":
        client = OpenAIClient() if SETTINGS.openai_api_key else StubClient()
    elif provider == "google":
        client = GoogleClient() if SETTINGS.google_api_key else StubClient()
    elif provider == "stub":
        client = StubClient()
    else:
        raise ValueError(f"Unknown provider: {provider}")
    _CLIENT_REGISTRY[provider] = client
    return client
