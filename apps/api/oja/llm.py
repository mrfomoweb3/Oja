"""Shared LLM client + cost accounting for every LLM call.

Two providers behind one `parse()`: Anthropic (Claude, structured outputs + prompt caching) and Groq
(OpenAI-compatible chat completions with strict JSON-schema output). LLM_PROVIDER picks one; when it
is empty, Groq is used if only GROQ_API_KEY is set. Callers see the same response shape either way
(.model, .usage with input/output tokens, ._request_id) and the same LLMUnavailable on any failure,
so the template fallbacks behave identically.
"""

from __future__ import annotations

import asyncio
import copy
import json
import re
from dataclasses import dataclass, field
from functools import lru_cache
from typing import Any

from .config import settings

# $ per million tokens (input, output). Anthropic: claude-api skill table, cached 2026-11-03.
# Groq: console.groq.com/docs/models, read 2026-12-18.
PRICE_PER_MTOK = {
    "claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0), "claude-haiku-5-5": (0.10, 0.50),
    "openai/gpt-oss-120b": (0.33, 0.71), "openai/gpt-oss-20b": (0.17, 0.36),
    "qwen/qwen3.8-27b": (0.80, 4.00),
}
FALLBACK_BETA = "server-side-fallback-2026-07-01"
GROQ_MAX_COMPLETION_TOKENS = 8192  # reasoning tokens count against this; our outputs are short
_GROQ_RETRYABLE = {429, 498, 500, 502, 503, 504}


class LLMUnavailable(Exception):
    """LLM down, refused, or returned nothing usable. Callers must not guess (§17.4)."""


def provider() -> str:
    s = settings()
    if s.llm_provider:
        return s.llm_provider.strip().lower()
    return "groq" if s.groq_api_key and not s.anthropic_api_key else "anthropic"


def default_model() -> str:
    return settings().groq_model if provider() == "groq" else settings().llm_model


@lru_cache
def client() -> Any:
    import anthropic

    key = settings().anthropic_api_key
    # No key: the SDK falls back to ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile.
    return anthropic.AsyncAnthropic(api_key=key) if key else anthropic.AsyncAnthropic()


@lru_cache
def groq_http() -> Any:
    import httpx

    return httpx.AsyncClient(base_url=settings().groq_base_url, timeout=httpx.Timeout(60.0, connect=10.0))


def cost_usd(model: str, usage: Any) -> float:
    pin, pout = PRICE_PER_MTOK.get(model, (0.0, 0.0))
    inp = (usage.input_tokens + (usage.cache_creation_input_tokens or 0) * 1.25
           + (usage.cache_read_input_tokens or 0) * 0.1)
    return round(float(inp * pin + usage.output_tokens * pout) / 1e6, 6)


async def parse(model: str, system: str, user: str, schema: type[Any], effort: str = "low",
                api: Any = None) -> tuple[Any, Any]:
    """Structured-output call. Returns (parsed_output, response). Raises LLMUnavailable."""
    if provider() == "groq":
        if model.startswith("claude"):  # a caller that still names the Claude default
            model = settings().groq_model
        return await _groq_parse(model, system, user, schema, effort, api or groq_http())
    return await _anthropic_parse(model, system, user, schema, effort, api)


# ---------------------------------------------------------------- Anthropic

async def _anthropic_parse(model: str, system: str, user: str, schema: type[Any], effort: str,
                           api: Any) -> tuple[Any, Any]:
    import anthropic

    try:
        resp = await (api or client()).beta.messages.parse(
            model=model,
            max_tokens=16000,
            system=[{"type": "text", "text": system}],
            cache_control={"type": "ephemeral"},
            messages=[{"role": "user", "content": user}],
            output_format=schema,
            output_config={"effort": effort},
            betas=[FALLBACK_BETA],
            fallbacks="default",
        )
    except (anthropic.APIConnectionError, anthropic.RateLimitError, anthropic.InternalServerError) as e:
        raise LLMUnavailable(f"{type(e).__name__}: {e}") from e
    except anthropic.APIStatusError as e:
        raise LLMUnavailable(f"API {e.status_code}: {e.message}") from e
    if resp.stop_reason == "refusal":
        raise LLMUnavailable("refusal")
    if resp.parsed_output is None:
        raise LLMUnavailable(f"no parsed output (stop_reason={resp.stop_reason})")
    return resp.parsed_output, resp


# ---------------------------------------------------------------- Groq

@dataclass
class Usage:
    input_tokens: int = 0
    output_tokens: int = 0
    cache_creation_input_tokens: int = 0
    cache_read_input_tokens: int = 0


@dataclass
class GroqResponse:
    model: str
    usage: Usage
    parsed_output: Any
    stop_reason: str | None = None
    _request_id: str | None = field(default=None)


def strict_schema(model_cls: type[Any]) -> dict[str, Any]:
    """Pydantic JSON schema -> the form Groq's strict mode requires: every object lists all its
    properties as required and sets additionalProperties false (optional fields stay nullable via
    anyOf null); defaults and string formats are dropped."""
    schema: dict[str, Any] = copy.deepcopy(model_cls.model_json_schema())

    def walk(node: Any) -> None:
        if isinstance(node, dict):
            node.pop("default", None)
            node.pop("format", None)
            if node.get("type") == "object" or "properties" in node:
                props = node.get("properties", {})
                node["required"] = list(props)
                node["additionalProperties"] = False
            for v in node.values():
                walk(v)
        elif isinstance(node, list):
            for v in node:
                walk(v)

    walk(schema)
    return schema


def _groq_effort(effort: str) -> str:
    return effort if effort in ("low", "medium", "high") else "medium"


GROQ_MAX_WAIT_S = 12.0


def _groq_wait(r: Any) -> float | None:
    """Seconds to wait from a 429's retry-after header or "try again in 3.2s" message; None = don't wait."""
    try:
        return max(0.5, float(r.headers.get("retry-after", "")))
    except (TypeError, ValueError):
        pass
    try:
        msg = r.json().get("error", {}).get("message", "")
    except ValueError:
        return None
    m = re.search(r"try again in ([0-9.]+)(ms|s)", msg)
    if not m:
        return None
    n = float(m.group(1))
    return max(0.5, n / 1000 if m.group(2) == "ms" else n)


async def _groq_parse(model: str, system: str, user: str, schema: type[Any], effort: str,
                      http: Any) -> tuple[Any, GroqResponse]:
    import httpx
    from pydantic import ValidationError

    key = settings().groq_api_key
    if not key:
        raise LLMUnavailable("GROQ_API_KEY not set")
    body = {
        "model": model,
        "messages": [{"role": "system", "content": system}, {"role": "user", "content": user}],
        "response_format": {"type": "json_schema", "json_schema": {
            "name": schema.__name__, "strict": True, "schema": strict_schema(schema)}},
        "max_completion_tokens": GROQ_MAX_COMPLETION_TOKENS,
        "temperature": 0.3,
    }
    if model.startswith("openai/gpt-oss"):
        body["reasoning_effort"] = _groq_effort(effort)
        body["include_reasoning"] = False
    waited = 0.0
    while True:
        try:
            r = await http.post("/chat/completions", json=body, headers={"Authorization": f"Bearer {key}"})
        except httpx.HTTPError as e:
            raise LLMUnavailable(f"{type(e).__name__}: {e}") from e
        wait = _groq_wait(r) if r.status_code == 429 else None
        if wait is None or waited + wait > GROQ_MAX_WAIT_S:
            break
        await asyncio.sleep(wait)  # a per-minute token limit: a short wait beats a template fallback
        waited += wait
    if r.status_code != 200:
        try:
            msg = r.json().get("error", {}).get("message", "")
        except ValueError:
            msg = r.text[:200]
        kind = "unavailable" if r.status_code in _GROQ_RETRYABLE else "error"
        raise LLMUnavailable(f"Groq {r.status_code} ({kind}): {msg}")
    data = r.json()
    choice = (data.get("choices") or [{}])[0]
    finish = choice.get("finish_reason")
    content = (choice.get("message") or {}).get("content") or ""
    u = data.get("usage") or {}
    # every prompt token at the full rate: Groq's cache discount isn't documented, and the per-listing
    # cost cap should err high
    usage = Usage(input_tokens=int(u.get("prompt_tokens") or 0), output_tokens=int(u.get("completion_tokens") or 0))
    try:
        parsed = schema.model_validate(json.loads(content))
    except (ValueError, ValidationError) as e:
        raise LLMUnavailable(f"no parsed output (finish_reason={finish}): {type(e).__name__}") from e
    return parsed, GroqResponse(model=str(data.get("model") or model), usage=usage, parsed_output=parsed,
                                stop_reason=finish, _request_id=r.headers.get("x-request-id"))
