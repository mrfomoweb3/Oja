"""Member API for the web profile (/me): sign-in from a bot link, read and edit the profile,
see your own markets, sign out, delete everything.

Auth: `Authorization: Bearer <session token>` from POST /api/auth/redeem. The web app keeps
that token in an httpOnly cookie and calls these routes from its server, never from the page.
"""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field, field_validator
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from .. import accounts
from ..agent.voice import ALWAYS_VOICE_ROLES
from ..db.models import BuyerProfile, Deal, Listing, Thread, User, VendorProfile
from ..dispatch import delete_user_data
from ..language.i18n import LANGS, t
from ..language.lexicon import commodities
from ..language.places import all_states, resolve
from ..language.render import unit_label
from ..onboarding import BUYER_TYPES
from ..profile import commodity_label
from ..storage import Storage
from .deps import get_session, get_storage

router = APIRouter(prefix="/api")


def _bearer(authorization: str | None) -> str:
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(401, "sign in required")
    return authorization.removeprefix("Bearer ").strip()


async def current_user(authorization: str | None = Header(default=None),
                       session: AsyncSession = Depends(get_session)) -> User:
    user = await accounts.user_for_session(session, _bearer(authorization))
    if user is None:
        raise HTTPException(401, "sign in required")
    return user


# --- sign-in -----------------------------------------------------------------------------

class RedeemIn(BaseModel):
    token: str = Field(min_length=10, max_length=200)


@router.post("/auth/redeem")
async def redeem(body: RedeemIn, session: AsyncSession = Depends(get_session)) -> dict[str, str]:
    opened = await accounts.redeem_login(session, body.token)
    if opened is None:  # unknown, used, expired or blocked: one answer for all
        raise HTTPException(410, "this sign-in link has expired or was already used")
    token, expires = opened
    return {"session_token": token, "expires_at": expires.isoformat()}


@router.post("/auth/logout", status_code=204)
async def logout(authorization: str | None = Header(default=None),
                 session: AsyncSession = Depends(get_session)) -> None:
    await accounts.revoke_session(session, _bearer(authorization))


# --- profile -----------------------------------------------------------------------------

def _num(v: Any) -> float | None:
    return float(v) if v is not None else None


async def profile_json(session: AsyncSession, user: User) -> dict[str, Any]:
    out: dict[str, Any] = {
        "id": str(user.id), "role": user.role, "display_name": user.display_name,
        "preferred_language": user.preferred_language,
        "prefers_voice": user.prefers_voice, "voice_always": user.role in ALWAYS_VOICE_ROLES,
        "location_text": None if user.location_text == "📍" else user.location_text,
        "shared_map_pin": user.lat is not None, "state": user.state,
        "has_phone": bool(user.phone), "consent_at": user.consent_at.isoformat() if user.consent_at else None,
        "member_since": user.created_at.isoformat(), "channel": user.channel,
        "buyer": None, "vendor": None,
    }
    if user.role == "buyer" and (bp := await session.get(BuyerProfile, user.id)) is not None:
        out["buyer"] = {"buyer_type": bp.buyer_type, "commodities": list(bp.commodities or []),
                        "states_served": list(bp.states_served or []), "max_qty": _num(bp.max_qty),
                        "can_pickup": bool(bp.can_pickup)}
    if user.role == "vendor" and (vp := await session.get(VendorProfile, user.id)) is not None:
        out["vendor"] = {"categories": list(vp.categories or []), "account_name": vp.account_name,
                         "social_handle": vp.social_handle, "years_active": _num(vp.years_active)}
    return out


@router.get("/me")
async def me(user: User = Depends(current_user), session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    return await profile_json(session, user)


def _clean(v: str | None, n: int) -> str | None:
    if v is None:
        return None
    v = " ".join(v.split())[:n]
    return v or None


class BuyerIn(BaseModel):
    buyer_type: Literal["aggregator", "processor", "restaurant", "trader", "other"] | None = None
    commodities: list[str] | None = Field(default=None, max_length=30)
    states_served: list[str] | None = Field(default=None, max_length=37)
    max_qty: float | None = Field(default=None, ge=0, le=1_000_000)
    can_pickup: bool | None = None

    @field_validator("commodities")
    @classmethod
    def _known_commodities(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        bad = [c for c in v if c not in commodities().ids]
        if bad:
            raise ValueError(f"unknown commodities: {', '.join(bad[:5])}")
        if not v:
            raise ValueError("pick at least one commodity")
        return list(dict.fromkeys(v))

    @field_validator("states_served")
    @classmethod
    def _known_states(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        bad = [s for s in v if s not in all_states()]
        if bad:
            raise ValueError(f"unknown states: {', '.join(bad[:5])}")
        if not v:
            raise ValueError("pick at least one state")
        return list(dict.fromkeys(v))


class VendorIn(BaseModel):
    categories: list[str] | None = Field(default=None, max_length=10)
    account_name: str | None = Field(default=None, max_length=200)
    social_handle: str | None = Field(default=None, max_length=200)
    years_active: float | None = Field(default=None, ge=0, le=100)

    @field_validator("categories")
    @classmethod
    def _cats(cls, v: list[str] | None) -> list[str] | None:
        if v is None:
            return v
        cats = list(dict.fromkeys(c for c in (_clean(x, 40) for x in v) if c))
        if not cats:
            raise ValueError("add at least one category")
        return [c.lower() for c in cats]


class ProfileIn(BaseModel):
    display_name: str | None = Field(default=None, max_length=200)
    preferred_language: Literal["yo", "ha", "ig", "pcm", "en"] | None = None
    location_text: str | None = Field(default=None, max_length=200)
    prefers_voice: bool | None = None
    buyer: BuyerIn | None = None
    vendor: VendorIn | None = None


@router.patch("/me")
async def update_me(body: ProfileIn, user: User = Depends(current_user),
                    session: AsyncSession = Depends(get_session)) -> dict[str, Any]:
    sent = body.model_fields_set
    if "display_name" in sent:
        user.display_name = _clean(body.display_name, 60)
    if body.preferred_language is not None:
        user.preferred_language = body.preferred_language
        user.onboarding = {**(user.onboarding or {}), "lang": body.preferred_language, "lang_streak": {}}
    if "location_text" in sent:
        text = _clean(body.location_text, 80)
        if text is None:
            raise HTTPException(422, "location can't be empty: matching needs it")
        if text != user.location_text:
            place = resolve(text)
            user.location_text, user.state = text, place.state if place else None
            user.lat = user.lng = None  # a typed place replaces an old map pin
    if body.prefers_voice is not None and user.role not in ALWAYS_VOICE_ROLES:
        user.prefers_voice = body.prefers_voice
    if body.buyer is not None:
        if user.role != "buyer":
            raise HTTPException(422, "only buyers have buyer details")
        bp = await session.get(BuyerProfile, user.id)
        if bp is None:
            bp = BuyerProfile(user_id=user.id, commodities=[], states_served=[])
            session.add(bp)
        for k in body.buyer.model_fields_set:
            setattr(bp, k, getattr(body.buyer, k))
    if body.vendor is not None:
        if user.role != "vendor":
            raise HTTPException(422, "only vendors have vendor details")
        vp = await session.get(VendorProfile, user.id)
        if vp is None:
            vp = VendorProfile(user_id=user.id, categories=[])
            session.add(vp)
        for k in body.vendor.model_fields_set:
            v = getattr(body.vendor, k)
            setattr(vp, k, _clean(v, 80) if isinstance(v, str) else v)
    await session.flush()
    return await profile_json(session, user)


# --- activity ----------------------------------------------------------------------------

@router.get("/me/activity")
async def activity(user: User = Depends(current_user),
                   session: AsyncSession = Depends(get_session)) -> list[dict[str, Any]]:
    """Farmers and shoppers: their own markets (with the private board link).
    Buyers and vendors: the markets they were invited to, with their own best offer only."""
    lang = user.preferred_language
    if user.role in ("farmer", "shopper"):
        rows = (await session.execute(select(Listing).where(Listing.owner_id == user.id)
                                      .order_by(Listing.created_at.desc()).limit(50))).scalars().all()
        deals = {d.listing_id: d for d in (await session.execute(
            select(Deal).where(Deal.listing_id.in_([li.id for li in rows])))).scalars()} if rows else {}
        return [{
            "kind": "own", "id": str(li.id), "status": li.status,
            "title": commodity_label(li.commodity_id, lang) if li.commodity_id else li.item_description,
            "quantity": _num(li.quantity), "unit": li.unit, "location": li.location_text,
        "title_en": commodity_label(li.commodity_id, "en") if li.commodity_id else li.item_description,
        "unit_label": unit_label(li.unit, "en", float(li.quantity or 1)) if li.unit else None,
            "created_at": li.created_at.isoformat(),
            "deal_price_ngn": deals[li.id].price_ngn if li.id in deals else None,
            "board_path": f"/live/{li.id}?t={li.share_token}" if li.share_token else None,
        } for li in rows]
    rows2 = (await session.execute(
        select(Thread, Listing).join(Listing, Thread.listing_id == Listing.id)
        .where(Thread.counterparty_id == user.id).order_by(Thread.created_at.desc()).limit(50))).all()
    won = {d.thread_id for d in (await session.execute(
        select(Deal).where(Deal.thread_id.in_([th.id for th, _ in rows2])))).scalars()} if rows2 else set()
    return [{
        "kind": "invited", "id": str(th.id), "status": th.status, "won": th.id in won,
        "title": commodity_label(li.commodity_id, lang) if li.commodity_id else li.item_description,
        "quantity": _num(li.quantity), "unit": li.unit, "location": li.location_text,
        "title_en": commodity_label(li.commodity_id, "en") if li.commodity_id else li.item_description,
        "unit_label": unit_label(li.unit, "en", float(li.quantity or 1)) if li.unit else None,
        "created_at": th.created_at.isoformat(), "your_best_offer_ngn": th.best_offer_ngn,
    } for th, li in rows2]


# --- delete ------------------------------------------------------------------------------

class DeleteIn(BaseModel):
    confirm: Literal["DELETE"]


@router.post("/me/delete", status_code=204)
async def delete_me(_: DeleteIn, user: User = Depends(current_user), session: AsyncSession = Depends(get_session),
                    storage: Storage = Depends(get_storage)) -> None:
    await delete_user_data(session, storage, user)


# --- form options (public) -----------------------------------------------------------------

@router.get("/profile-options")
async def options() -> dict[str, Any]:
    return {
        "languages": [{"id": lg, "label": t("language_label", lg)} for lg in LANGS],
        "buyer_types": list(BUYER_TYPES),
        "commodities": sorted(({"id": c, "label": commodity_label(c, "en")} for c in commodities().ids),
                              key=lambda c: c["label"]),
        "states": sorted(all_states()),
    }

