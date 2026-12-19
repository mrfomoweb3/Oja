"""Groq provider: request shape, strict schema, response mapping, and every failure -> LLMUnavailable."""

from __future__ import annotations

import json

import httpx
import pytest
from pydantic import BaseModel

from oja import llm
from oja.config import settings
from oja.language.render import RenderOut
from oja.language.understand import LLMIntent


class Item(BaseModel):
    name: str
    note: str | None = None
    count: int = 1


@pytest.fixture
def groq(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "gk-test")
    settings.cache_clear()
    yield
    settings.cache_clear()


def _client(handler) -> httpx.AsyncClient:
    return httpx.AsyncClient(base_url="https://groq.test/openai/v1", transport=httpx.MockTransport(handler))


def _ok(content: dict, model: str = "openai/gpt-oss-120b") -> httpx.Response:
    return httpx.Response(200, headers={"x-request-id": "req_1"}, json={
        "model": model,
        "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": json.dumps(content)}}],
        "usage": {"prompt_tokens": 1000, "completion_tokens": 200, "total_tokens": 1200},
    })


def test_provider_resolution(monkeypatch):
    for k in ("LLM_PROVIDER", "GROQ_API_KEY", "ANTHROPIC_API_KEY"):
        monkeypatch.setenv(k, "")  # an empty env value also overrides a local .env file
    settings.cache_clear()
    assert llm.provider() == "anthropic" and llm.default_model() == settings().llm_model
    monkeypatch.setenv("GROQ_API_KEY", "gk")
    settings.cache_clear()
    assert llm.provider() == "groq" and llm.default_model() == "openai/gpt-oss-120b"
    monkeypatch.setenv("ANTHROPIC_API_KEY", "ak")  # both keys, no explicit choice: Anthropic
    settings.cache_clear()
    assert llm.provider() == "anthropic"
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    settings.cache_clear()
    assert llm.provider() == "groq"
    settings.cache_clear()


def test_strict_schema_requires_every_field_and_closes_objects():
    s = llm.strict_schema(Item)
    assert s["required"] == ["name", "note", "count"] and s["additionalProperties"] is False
    assert "default" not in json.dumps(s)
    nested = llm.strict_schema(LLMIntent)
    for d in nested["$defs"].values():
        if d.get("type") == "object":
            assert d["additionalProperties"] is False and set(d["required"]) == set(d["properties"])


async def test_parse_sends_strict_json_schema_and_maps_response(groq):
    seen = {}

    def handler(req: httpx.Request) -> httpx.Response:
        seen["auth"] = req.headers["authorization"]
        seen["body"] = json.loads(req.content)
        return _ok({"text": "Ẹ kú àṣẹ̀ṣẹ̀jí"})

    parsed, resp = await llm.parse("claude-sonnet-5-5", "sys", "user", RenderOut, api=_client(handler))
    assert parsed.text == "Ẹ kú àṣẹ̀ṣẹ̀jí"
    b = seen["body"]
    assert seen["auth"] == "Bearer gk-test"
    assert b["model"] == "openai/gpt-oss-120b"  # the Claude default is swapped for the Groq model
    assert b["response_format"]["type"] == "json_schema"
    assert b["response_format"]["json_schema"]["strict"] is True
    assert b["response_format"]["json_schema"]["schema"]["additionalProperties"] is False
    assert b["messages"][0] == {"role": "system", "content": "sys"}
    assert b["reasoning_effort"] == "low" and b["include_reasoning"] is False
    assert resp.model == "openai/gpt-oss-120b" and resp._request_id == "req_1"
    assert llm.cost_usd(resp.model, resp.usage) == round((1000 * 0.33 + 200 * 0.71) / 1e6, 6)


@pytest.mark.parametrize("status", [429, 498, 500, 503, 400, 401])
async def test_http_errors_are_unavailable(groq, status):
    def handler(req):
        return httpx.Response(status, json={"error": {"message": "nope", "type": "x"}})

    with pytest.raises(llm.LLMUnavailable, match=f"Groq {status}"):
        await llm.parse("openai/gpt-oss-120b", "s", "u", RenderOut, api=_client(handler))


async def test_connection_error_is_unavailable(groq):
    def handler(req):
        raise httpx.ConnectError("down")

    with pytest.raises(llm.LLMUnavailable, match="ConnectError"):
        await llm.parse("openai/gpt-oss-120b", "s", "u", RenderOut, api=_client(handler))


async def test_invalid_or_truncated_json_is_unavailable(groq):
    def handler(req):
        return httpx.Response(200, json={"model": "openai/gpt-oss-120b", "usage": {},
                                         "choices": [{"finish_reason": "length", "message": {"content": '{"te'}}]})

    with pytest.raises(llm.LLMUnavailable, match="finish_reason=length"):
        await llm.parse("openai/gpt-oss-120b", "s", "u", RenderOut, api=_client(handler))


async def test_schema_mismatch_is_unavailable(groq):
    with pytest.raises(llm.LLMUnavailable):
        await llm.parse("openai/gpt-oss-120b", "s", "u", RenderOut, api=_client(lambda r: _ok({"wrong": 1})))


async def test_missing_key_is_unavailable(monkeypatch):
    monkeypatch.setenv("LLM_PROVIDER", "groq")
    monkeypatch.setenv("GROQ_API_KEY", "")
    settings.cache_clear()
    with pytest.raises(llm.LLMUnavailable, match="GROQ_API_KEY"):
        await llm.parse("openai/gpt-oss-120b", "s", "u", RenderOut, api=_client(lambda r: _ok({"text": "x"})))
    settings.cache_clear()


async def test_non_reasoning_model_gets_no_reasoning_params(groq):
    seen = {}

    def handler(req):
        seen["body"] = json.loads(req.content)
        return _ok({"text": "ok"}, model="qwen/qwen3.8-27b")

    await llm.parse("qwen/qwen3.8-27b", "s", "u", RenderOut, api=_client(handler))
    assert "include_reasoning" not in seen["body"]


async def test_rate_limit_waits_then_retries(groq, monkeypatch):
    slept: list[float] = []

    async def fake_sleep(s: float) -> None:
        slept.append(s)

    monkeypatch.setattr(llm.asyncio, "sleep", fake_sleep)
    calls = []

    def handler(req):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(429, json={"error": {"message": "Rate limit reached ... Please try again in 3.285s."}})
        if len(calls) == 2:
            return httpx.Response(429, headers={"retry-after": "2"}, json={"error": {"message": "slow down"}})
        return _ok({"text": "hi"})

    out, _ = await llm.parse("openai/gpt-oss-120b", "s", "u", RenderOut, api=_client(handler))
    assert out.text == "hi" and slept == [3.285, 2.0]


async def test_rate_limit_gives_up_past_the_wait_cap(groq, monkeypatch):
    async def fake_sleep(s: float) -> None:
        return None

    monkeypatch.setattr(llm.asyncio, "sleep", fake_sleep)

    def handler(req):
        return httpx.Response(429, json={"error": {"message": "Please try again in 7s."}})

    with pytest.raises(llm.LLMUnavailable, match="Groq 429"):
        await llm.parse("openai/gpt-oss-120b", "s", "u", RenderOut, api=_client(handler))
