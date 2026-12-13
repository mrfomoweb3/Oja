"""Vendor risk score for shopper mode (spec §10).

A signal, not a verdict: the reasons are shown to the shopper as "risk signs", never as an
accusation. Computed before inviting (profile signals only) and again before recommending
(adds price and message signals).

    score >= WARN    -> may still win, but the shopper is warned with the reasons
    score >= EXCLUDE -> never invited / never recommended

Deterministic on purpose: every point of the score can be traced to a field or a phrase.
"""

from __future__ import annotations

import re
import statistics
import unicodedata
from dataclasses import dataclass, field

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from ..db.models import Message, Report, User, VendorProfile

WARN = 0.5
EXCLUDE = 0.7
WEIGHTS = {
    "name_mismatch": 0.30,
    "new_account": 0.20,
    "low_price": 0.25,
    "pressure": 0.15,
    "no_pod": 0.10,
    "reported": 0.30,
}
NEW_ACCOUNT_YEARS = 0.25  # < 3 months
LOW_PRICE_RATIO = 0.6  # < 60% of the median of the other quotes

# Pressure ("pay now or lose it", "no refund", "only transfer") and refusing pay-on-delivery /
# inspection. Matched on diacritic-free lowercase text. Non-English phrases are DRAFT (native review).
PRESSURE = [
    "pay now", "pay first", "or lose it", "no refund", "only transfer", "transfer only",
    "today only", "first come first serve", "send money first", "pay upfront", "pay up front",
    "pay sharp", "if you no pay now", "na transfer only", "money first", "no refund o",
    "san owo bayi", "e san owo ni kiakia",  # yo
    "ka biya yanzu", "biya da wuri", "babu maida kudi",  # ha
    "kwuo ugbu a", "zipu ego ugbu a",  # ig
]
NO_POD = [
    "no pay on delivery", "no payment on delivery", "no pod", "no inspection", "can't inspect",
    "cannot inspect", "no pay after", "pay before delivery", "pay before you see", "no inspect",
    "no be pay on delivery", "we no dey do pay on delivery",
    "ko si sisan leyin", "babu biya bayan isowa", "enweghi ikwu ugwo mgbe o rutere",
]
_STOP_TOKENS = {"and", "the", "ltd", "limited", "enterprise", "enterprises", "ventures", "global", "store",
                "stores", "nig", "nigeria", "co", "company", "services", "shop", "hub", "plus", "&"}


def fold(text: str) -> str:
    t = unicodedata.normalize("NFKD", text or "").lower()
    t = "".join(c for c in t if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", t.replace("ƙ", "k").replace("ɗ", "d").replace("ɓ", "b").replace("ƴ", "y")).strip()


def _tokens(text: str | None) -> set[str]:
    return {w for w in re.findall(r"[a-z0-9]+", fold(text or "")) if len(w) > 1 and w not in _STOP_TOKENS}


def name_mismatch(account_name: str | None, *names: str | None) -> bool:
    """True when the bank account name shares no word with the business/display name or handle.
    Unknown (no account name, or nothing to compare with) is not a mismatch."""
    acct = _tokens(account_name)
    others: set[str] = set()
    for n in names:
        others |= _tokens((n or "").lstrip("@").replace("_", " ").replace(".", " "))
    if not acct or not others:
        return False
    return not (acct & others)


def phrases(texts: list[str], bank: list[str]) -> list[str]:
    joined = " | ".join(fold(t) for t in texts)
    return [p for p in bank if p in joined]


@dataclass
class Risk:
    score: float
    signals: list[str] = field(default_factory=list)
    evidence: dict[str, object] = field(default_factory=dict)

    @property
    def warn(self) -> bool:
        return self.score >= WARN

    @property
    def excluded(self) -> bool:
        return self.score >= EXCLUDE


def score(signals: list[str], evidence: dict[str, object] | None = None) -> Risk:
    s = round(min(sum(WEIGHTS[k] for k in signals), 1.0), 2)
    return Risk(s, signals, evidence or {})


def profile_signals(vendor: User, profile: VendorProfile | None, reports: int) -> tuple[list[str], dict[str, object]]:
    sig: list[str] = []
    ev: dict[str, object] = {}
    if profile is not None:
        if name_mismatch(profile.account_name, vendor.display_name, profile.social_handle):
            sig.append("name_mismatch")
            ev["account_name"] = profile.account_name
        if profile.years_active is not None and float(profile.years_active) < NEW_ACCOUNT_YEARS:
            sig.append("new_account")
            ev["years_active"] = float(profile.years_active)
    if reports > 0:
        sig.append("reported")
        ev["reports"] = reports
    return sig, ev


def price_signal(quote: int | None, others: list[int]) -> bool:
    """Too good to be true: below 60% of the median of at least two other sellers' quotes."""
    if quote is None or len(others) < 2:
        return False
    return quote < LOW_PRICE_RATIO * statistics.median(others)


async def report_count(session: AsyncSession, user_id: object) -> int:
    n = (await session.execute(select(func.count()).select_from(Report)
                               .where(Report.reported_user_id == user_id))).scalar_one()
    return int(n)


async def before_invite(session: AsyncSession, vendor: User, profile: VendorProfile | None) -> Risk:
    sig, ev = profile_signals(vendor, profile, await report_count(session, vendor.id))
    return score(sig, ev)


async def before_recommend(session: AsyncSession, vendor: User, profile: VendorProfile | None, thread_id: object,
                           quote: int | None, other_quotes: list[int]) -> Risk:
    sig, ev = profile_signals(vendor, profile, await report_count(session, vendor.id))
    if price_signal(quote, other_quotes):
        sig.append("low_price")
        ev["quote"], ev["other_quotes"] = quote, other_quotes
    rows = (await session.execute(select(Message.text_original).where(
        Message.thread_id == thread_id, Message.direction == "in"))).scalars().all()
    texts = [t for t in rows if t]
    if hits := phrases(texts, PRESSURE):
        sig.append("pressure")
        ev["pressure"] = hits
    if hits := phrases(texts, NO_POD):
        sig.append("no_pod")
        ev["no_pod"] = hits
    return score(sig, ev)
