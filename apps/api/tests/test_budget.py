"""Per-listing cost guard (§16): over budget → templates, the market keeps running."""

from __future__ import annotations

from datetime import timedelta
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import select

from oja.agent.acts import Act
from oja.agent.budget import spent_usd
from oja.db.models import AgentEvent
from oja.language.render import template_render
from tests.test_negotiation import offer, say, setup_market, the_listing, to

pytestmark = pytest.mark.asyncio


class PricyRenderer:
    """A stand-in LLM renderer: correct text, $0.20 a call."""

    def __init__(self) -> None:
        self.calls = 0

    async def render_text(self, act: Act, lang: str, honorific: str | None) -> tuple[str, float]:
        self.calls += 1
        return template_render(act, lang), 0.20


async def test_over_budget_listing_switches_to_templates(session: Any, tmp_path: Path) -> None:
    s, und, deps, clock, b = await setup_market(session, tmp_path)  # outreach rendered from templates (no LLM)
    li = await the_listing(session)
    clock.now = li.activated_at + timedelta(seconds=1)  # type: ignore[operator]
    llm = PricyRenderer()
    deps.renderer = llm
    for amount in (26_000, 27_000, 28_000, 29_000, 29_500):
        await say(session, s, und, "b1", offer("yo", amount))
    assert llm.calls == 3  # $0.60 spent after 3 calls: the cap ($0.50) stops the LLM
    assert await spent_usd(session, li.id) == pytest.approx(0.60 + 5 * 0.001)  # + understanding, $0.001 a message
    guard = (await session.execute(select(AgentEvent).where(AgentEvent.node == "cost_guard"))).scalars().all()
    assert len(guard) == 1 and guard[0].decision["now"] == "templates"
    assert len(to(s, "b1")) == 1 + 5  # every offer still got an answer
