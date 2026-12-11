"""Shared Anthropic client + cost accounting for every LLM call."""

from __future__ import annotations

from functools import lru_cache
from typing import Any

from .config import settings

# $ per million tokens (input, output) — claude-api skill table, cached 2026-11-03.
PRICE_PER_MTOK = {"claude-sonnet-5-5": (2.0, 10.0), "claude-opus-5-5": (4.0, 20.0), "claude-haiku-5-5": (0.10, 0.50)}
FALLBACK_BETA = "server-side-fallback-2026-07-01"


class LLMUnavailable(Exception):
    """LLM down, refused, or returned nothing usable. Callers must not guess (§17.4)."""


@lru_cache
def client() -> Any:
    import anthropic

    key = settings().anthropic_api_key
    # No key: the SDK falls back to ANTHROPIC_AUTH_TOKEN or an `ant auth login` profile.
    return anthropic.AsyncAnthropic(api_key=key) if key else anthropic.AsyncAnthropic()


def cost_usd(model: str, usage: Any) -> float:
    pin, pout = PRICE_PER_MTOK.get(model, (0.0, 0.0))
    inp = (usage.input_tokens + (usage.cache_creation_input_tokens or 0) * 1.25
           + (usage.cache_read_input_tokens or 0) * 0.1)
    return round(float(inp * pin + usage.output_tokens * pout) / 1e6, 6)


async def parse(model: str, system: str, user: str, schema: type[Any], effort: str = "low",
                api: Any = None) -> tuple[Any, Any]:
    """Structured-output call with prompt caching and the default refusal fallback.
    Returns (parsed_output, response). Raises LLMUnavailable."""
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
