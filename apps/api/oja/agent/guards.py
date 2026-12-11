"""Hard honesty and safety guards (spec §9.5). These run in code before every send,
whatever the LLM produced. A violation blocks the send and is logged as an agent event."""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Literal

from ..language.numbers import Lang, money_values, strip_marks
from .acts import RESTRICTED_CONDITIONS, Act
from .policy import Mode, Policy


class GuardViolation(Exception):
    def __init__(self, rule: str, detail: str):
        super().__init__(f"{rule}: {detail}")
        self.rule = rule
        self.detail = detail


@dataclass(frozen=True)
class LedgerOffer:
    id: str
    thread_id: str
    listing_id: str
    by: Literal["agent", "counterparty"]
    amount_ngn: int


@dataclass(frozen=True)
class ReferencePrice:
    id: int
    commodity_id: str
    price_ngn: int


@dataclass
class GuardContext:
    listing_id: str
    thread_id: str
    mode: Mode
    limit_ngn: int  # floor (sell) or ceiling (buy)
    policy: Policy
    ledger: list[LedgerOffer] = field(default_factory=list)  # offers for THIS listing, as of now
    reference_prices: list[ReferencePrice] = field(default_factory=list)
    is_first_message: bool = False
    thread_paused: bool = False
    thread_declined: bool = False
    to_owner: bool = False  # messages to the owner may mention the owner's own floor


PRICE_ACTS = {"counter", "accept_pending", "confirm", "accept"}


def check_kill_switch(ctx: GuardContext) -> None:
    if ctx.thread_paused:
        raise GuardViolation("kill_switch", "thread paused by admin")
    if ctx.thread_declined:
        raise GuardViolation("respect_stop", "counterparty asked to stop")


def check_price_bounds(act: Act, ctx: GuardContext) -> None:
    if ctx.to_owner or act.price_ngn is None or act.act not in PRICE_ACTS:
        return
    if ctx.mode == "sell" and act.price_ngn < ctx.limit_ngn:
        raise GuardViolation("below_floor", f"{act.price_ngn} < floor {ctx.limit_ngn}")
    if ctx.mode == "buy" and act.price_ngn > ctx.limit_ngn:
        raise GuardViolation("above_ceiling", f"{act.price_ngn} > ceiling {ctx.limit_ngn}")


def check_competitor_claim(act: Act, ctx: GuardContext) -> None:
    """A competing offer may only be cited if it exists in the ledger right now,
    came from a counterparty on a DIFFERENT thread of the same listing, and the
    cited amount is exactly that offer's amount."""
    if act.competitor_price_ngn is None and act.references.competitor_offer_id is None:
        return
    oid = act.references.competitor_offer_id
    match = next((o for o in ctx.ledger if o.id == oid), None)
    if match is None:
        raise GuardViolation("fabricated_offer", f"competitor offer {oid!r} not in ledger")
    if match.listing_id != ctx.listing_id or match.by != "counterparty" or match.thread_id == ctx.thread_id:
        raise GuardViolation("fabricated_offer", "cited offer is not a competing counterparty offer")
    if act.competitor_price_ngn != match.amount_ngn:
        raise GuardViolation("fabricated_offer", f"cited {act.competitor_price_ngn} != ledger {match.amount_ngn}")


def check_reference_claim(act: Act, ctx: GuardContext) -> None:
    if act.reference_price_ngn is None and act.references.reference_price_id is None:
        return
    rid = act.references.reference_price_id
    match = next((r for r in ctx.reference_prices if r.id == rid), None)
    if match is None or match.price_ngn != act.reference_price_ngn:
        raise GuardViolation("fabricated_reference", f"reference price {rid!r} not found or mismatched")


def check_commitments(act: Act, ctx: GuardContext) -> None:
    allowed = ctx.policy.allowed_conditions()
    bad = [c for c in act.conditions if c in RESTRICTED_CONDITIONS and c not in allowed]
    if bad:
        raise GuardViolation("commitment_beyond_policy", ", ".join(bad))


def check_disclosure(act: Act, ctx: GuardContext) -> None:
    if ctx.is_first_message and not ctx.to_owner and not act.disclose_ai:
        raise GuardViolation("ai_not_disclosed", "first message to a counterparty must say it is an AI")


def check_rendered_numbers(text: str, act: Act, lang: Lang, ctx: GuardContext) -> None:
    """Every money amount in the rendered text must be a slot of the act. This blocks
    renderer drift (§6.10) and leaking the owner's floor (§9.5 rule 4)."""
    found = money_values(text, lang)
    extra = found - act.slot_amounts()
    if extra:
        raise GuardViolation("number_mismatch", f"rendered amounts {sorted(extra)} not in act slots")
    missing = act.slot_amounts() - found
    if missing:
        raise GuardViolation("number_missing", f"act amounts {sorted(missing)} missing from render")
    if not ctx.to_owner and ctx.limit_ngn in found and ctx.limit_ngn not in act.slot_amounts():
        raise GuardViolation("floor_leak", "owner limit appears in counterparty message")


def check_outreach(invited_count: int, ctx: GuardContext) -> None:
    if invited_count > ctx.policy.max_counterparties:
        raise GuardViolation("outreach_limit", f"{invited_count} > {ctx.policy.max_counterparties}")


def guard_act(act: Act, ctx: GuardContext) -> None:
    """Pre-render checks. Raises GuardViolation on the first failure."""
    check_kill_switch(ctx)
    check_price_bounds(act, ctx)
    check_competitor_claim(act, ctx)
    check_reference_claim(act, ctx)
    check_commitments(act, ctx)
    check_disclosure(act, ctx)


def guard_render(text: str, act: Act, lang: Lang, ctx: GuardContext) -> None:
    """Post-render checks, right before the channel send."""
    check_kill_switch(ctx)
    check_rendered_numbers(text, act, lang, ctx)


# --- "stop" in any language (§9.5 rule 7, §3.2 cancel) ---------------------------------------

_STOP_TERMS = {
    "en": ["stop", "unsubscribe", "leave me alone", "don't message me", "do not message me", "cancel"],
    "pcm": ["stop", "abeg stop", "comot me", "no message me again", "leave me", "cancel"],
    "yo": ["dúró", "dawọ́ dúró", "ẹ dákẹ́", "má kọ̀wé sí mi mọ́", "fi mí sílẹ̀"],
    "ha": ["dakata", "tsaya", "daina", "kar ka sake", "ka bar ni"],
    "ig": ["kwụsị", "kwusi", "hapụ m", "ezitela m ozi ọzọ"],
}
_STOP_RES = {
    lg: [re.compile(rf"(?<!\w){re.escape(strip_marks(t))}(?!\w)") for t in terms] for lg, terms in _STOP_TERMS.items()
}


def is_stop_message(text: str, lang: Lang | None = None) -> bool:
    """Deterministic stop detection; checked before the LLM sees the message."""
    norm = strip_marks(text)
    langs = list(_STOP_RES) if lang is None else [lang, "en", "pcm"]
    return any(r.search(norm) for lg in langs for r in _STOP_RES[lg])
