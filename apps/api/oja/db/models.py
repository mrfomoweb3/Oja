"""SQLAlchemy 2 models mirroring spec §7.

Deviations (docs/DECISIONS.md): users.geo is lat/lng floats (PostGIS optional);
vectors live with Mem0, not here; users gains `onboarding` (JSONB step state) and
`blocked`; a `reports` table backs the vendor-risk "reported by others" signal.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


def _uuid() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


def _now() -> Mapped[datetime]:
    # clock_timestamp(), not now(): now() is fixed per transaction, and several ledger rows
    # written in one transaction must still sort in the order they were written.
    return mapped_column(DateTime(timezone=True), nullable=False, server_default=func.clock_timestamp())


LANGS = "('yo','ha','ig','pcm','en')"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("channel", "channel_user_id"),
        CheckConstraint("channel in ('telegram','whatsapp','web')", name="users_channel"),
        CheckConstraint("role in ('farmer','buyer','shopper','vendor','admin')", name="users_role"),
        CheckConstraint(f"preferred_language in {LANGS}", name="users_lang"),
    )
    id: Mapped[uuid.UUID] = _uuid()
    channel: Mapped[str] = mapped_column(Text, nullable=False)
    channel_user_id: Mapped[str] = mapped_column(Text, nullable=False)
    role: Mapped[str] = mapped_column(Text, nullable=False)
    display_name: Mapped[str | None] = mapped_column(Text)
    preferred_language: Mapped[str] = mapped_column(Text, nullable=False)
    prefers_voice: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    honorific: Mapped[str | None] = mapped_column(Text)
    location_text: Mapped[str | None] = mapped_column(Text)
    lga: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(Text)
    lat: Mapped[float | None] = mapped_column(Float)
    lng: Mapped[float | None] = mapped_column(Float)
    phone: Mapped[str | None] = mapped_column(Text)  # only shared after a confirmed deal (§15.4)
    consent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    onboarding: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    blocked: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = _now()


class BuyerProfile(Base):
    __tablename__ = "buyer_profiles"
    __table_args__ = (
        CheckConstraint(
            "buyer_type in ('aggregator','processor','restaurant','trader','other')", name="buyer_type"
        ),
        Index("ix_buyer_commodities", "commodities", postgresql_using="gin"),
    )
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    buyer_type: Mapped[str | None] = mapped_column(Text)
    commodities: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    states_served: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    min_qty: Mapped[float | None] = mapped_column(Numeric)
    max_qty: Mapped[float | None] = mapped_column(Numeric)
    can_pickup: Mapped[bool] = mapped_column(Boolean, server_default="true")
    reliability_score: Mapped[float] = mapped_column(Numeric, server_default="0.5")
    opted_out: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False, server_default="{}")  # commodities
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class VendorProfile(Base):
    __tablename__ = "vendor_profiles"
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), primary_key=True)
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text), nullable=False)
    account_name: Mapped[str | None] = mapped_column(Text)
    bank_name: Mapped[str | None] = mapped_column(Text)  # NO account numbers stored
    social_handle: Mapped[str | None] = mapped_column(Text)
    years_active: Mapped[float | None] = mapped_column(Numeric)
    is_demo: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class Listing(Base):
    __tablename__ = "listings"
    __table_args__ = (
        CheckConstraint("mode in ('sell','buy')", name="listings_mode"),
        CheckConstraint(
            "status in ('draft','awaiting_readback','active','closing','closed_won','closed_no_deal','cancelled')",
            name="listings_status",
        ),
    )
    id: Mapped[uuid.UUID] = _uuid()
    mode: Mapped[str] = mapped_column(Text, nullable=False)
    owner_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    commodity_id: Mapped[str | None] = mapped_column(Text)
    item_description: Mapped[str | None] = mapped_column(Text)
    quantity: Mapped[float | None] = mapped_column(Numeric)
    unit: Mapped[str | None] = mapped_column(Text)
    unit_kg_estimate: Mapped[float | None] = mapped_column(Numeric)
    location_text: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str | None] = mapped_column(Text)
    floor_price_ngn: Mapped[int | None] = mapped_column(Integer)  # sell: min; buy: max
    target_price_ngn: Mapped[int | None] = mapped_column(Integer)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    policy: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False, server_default="{}")
    status: Mapped[str] = mapped_column(Text, nullable=False)
    share_token: Mapped[str | None] = mapped_column(Text, unique=True)
    source_message_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    opening_ask_ngn: Mapped[int | None] = mapped_column(Integer)
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    winner_thread_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    created_at: Mapped[datetime] = _now()


class Thread(Base):
    __tablename__ = "threads"
    __table_args__ = (
        UniqueConstraint("listing_id", "counterparty_id"),
        CheckConstraint(
            "status in ('invited','engaged','offer_made','countered','accepted','released','declined','timeout','paused')",
            name="threads_status",
        ),
        Index("ix_threads_listing", "listing_id"),
    )
    id: Mapped[uuid.UUID] = _uuid()
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"), nullable=False)
    counterparty_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id"), nullable=False)
    status: Mapped[str] = mapped_column(Text, nullable=False)
    best_offer_ngn: Mapped[int | None] = mapped_column(Integer)
    offer_unit: Mapped[str | None] = mapped_column(Text)
    rounds: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_agent_ask_ngn: Mapped[int | None] = mapped_column(Integer)
    is_simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = _now()
    hostile_count: Mapped[int] = mapped_column(Integer, nullable=False, server_default="0")
    last_activity_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    agent_paused: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")


class Message(Base):
    __tablename__ = "messages"
    __table_args__ = (
        CheckConstraint("direction in ('in','out')", name="messages_direction"),
        CheckConstraint("modality in ('text','voice')", name="messages_modality"),
        Index("ix_messages_thread_created", "thread_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = _uuid()
    thread_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("threads.id", ondelete="CASCADE"))
    listing_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("listings.id", ondelete="CASCADE"))
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    direction: Mapped[str] = mapped_column(Text, nullable=False)
    modality: Mapped[str] = mapped_column(Text, nullable=False)
    language: Mapped[str | None] = mapped_column(Text)
    text_original: Mapped[str | None] = mapped_column(Text)
    text_tonemarked: Mapped[str | None] = mapped_column(Text)
    gloss_en: Mapped[str | None] = mapped_column(Text)
    audio_path: Mapped[str | None] = mapped_column(Text)
    audio_seconds: Mapped[float | None] = mapped_column(Float)
    intent: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    act: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    channel_message_id: Mapped[str | None] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, nullable=False, server_default="false")
    created_at: Mapped[datetime] = _now()


class Offer(Base):
    """Append-only offer ledger. Guards check competitor claims against this table."""

    __tablename__ = "offers"
    __table_args__ = (
        CheckConstraint("by in ('agent','counterparty')", name="offers_by"),
        Index("ix_offers_thread_created", "thread_id", "created_at"),
    )
    id: Mapped[uuid.UUID] = _uuid()
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("threads.id"), nullable=False)
    by: Mapped[str] = mapped_column(Text, nullable=False)
    amount_ngn: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    converted_from: Mapped[str | None] = mapped_column(Text)
    conditions: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    message_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("messages.id"))
    created_at: Mapped[datetime] = _now()


class Deal(Base):
    __tablename__ = "deals"
    id: Mapped[uuid.UUID] = _uuid()
    listing_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("listings.id"), unique=True, nullable=False)
    thread_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("threads.id"), nullable=False)
    price_ngn: Mapped[int] = mapped_column(Integer, nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    quantity: Mapped[float] = mapped_column(Numeric, nullable=False)
    total_ngn: Mapped[int] = mapped_column(BigInteger, nullable=False)
    pickup_window: Mapped[str | None] = mapped_column(Text)
    conditions: Mapped[list[str] | None] = mapped_column(ARRAY(Text))
    deal_sheet_path: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()


class AgentEvent(Base):
    __tablename__ = "agent_events"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    listing_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    thread_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    node: Mapped[str] = mapped_column(Text, nullable=False)
    decision: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    llm_trace_id: Mapped[str | None] = mapped_column(Text)
    cost_usd: Mapped[float | None] = mapped_column(Numeric(10, 5))
    created_at: Mapped[datetime] = _now()


class ReferencePrice(Base):
    __tablename__ = "reference_prices"
    __table_args__ = (
        Index("ix_refprice_lookup", "commodity_id", "state", "observed_on"),
    )
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    commodity_id: Mapped[str] = mapped_column(Text, nullable=False)
    unit: Mapped[str] = mapped_column(Text, nullable=False)
    state: Mapped[str | None] = mapped_column(Text)
    market: Mapped[str | None] = mapped_column(Text)
    price_ngn: Mapped[int] = mapped_column(Integer, nullable=False)
    source: Mapped[str] = mapped_column(Text, nullable=False)  # nbs_food_price_watch | deal | manual
    observed_on: Mapped[date] = mapped_column(Date, nullable=False)


class LexiconTerm(Base):
    __tablename__ = "lexicon_terms"
    __table_args__ = (CheckConstraint("kind in ('commodity','unit','phrase')", name="lexicon_kind"),)
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    kind: Mapped[str | None] = mapped_column(Text)
    canonical_id: Mapped[str] = mapped_column(Text, nullable=False)
    lang: Mapped[str] = mapped_column(Text, nullable=False)
    term: Mapped[str] = mapped_column(Text, nullable=False)
    approved: Mapped[bool] = mapped_column(Boolean, server_default="false")
    source: Mapped[str] = mapped_column(Text, server_default="seed")


class TelegramUpdate(Base):
    __tablename__ = "telegram_updates"
    update_id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=False)
    received_at: Mapped[datetime] = _now()


class Report(Base):
    __tablename__ = "reports"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    reported_user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reporter_user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    reason: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()


class WebLogin(Base):
    """A one-time sign-in link the bot sends on /web. Only the SHA-256 of the token is stored."""

    __tablename__ = "web_logins"
    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    used_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class WebSession(Base):
    """A signed-in browser. Only the SHA-256 of the session token is stored."""

    __tablename__ = "web_sessions"
    token_hash: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()
