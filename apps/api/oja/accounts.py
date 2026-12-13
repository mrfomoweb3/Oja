"""Web sign-in for people who signed up in the bot (no passwords, no email).

Telegram is the identity: the bot sends a one-time link on /web; the web app trades it
for a session. Both tokens are random 256-bit strings; only their SHA-256 is stored, so a
database leak gives nobody a working link or session.

  issue_login(user)      -> raw link token   (15 min, works once)
  redeem_login(raw)      -> raw session token (30 days) or None
  user_for_session(raw)  -> User or None      (expired / blocked → None)
  revoke_session(raw)
"""

from __future__ import annotations

import hashlib
import secrets
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from .db.models import User, WebLogin, WebSession

LOGIN_TTL = timedelta(minutes=15)
SESSION_TTL = timedelta(days=30)
MAX_OPEN_LOGINS = 5  # per user; older unused links are dropped first


def _hash(raw: str) -> str:
    return hashlib.sha256(raw.encode()).hexdigest()


def _now() -> datetime:
    return datetime.now(UTC)


async def issue_login(session: AsyncSession, user: User) -> str:
    now = _now()
    await session.execute(delete(WebLogin).where(
        WebLogin.user_id == user.id, (WebLogin.expires_at < now) | WebLogin.used_at.is_not(None)))
    open_links = (await session.execute(select(WebLogin.token_hash).where(WebLogin.user_id == user.id)
                                        .order_by(WebLogin.created_at.desc()))).scalars().all()
    if len(open_links) >= MAX_OPEN_LOGINS:
        await session.execute(delete(WebLogin).where(WebLogin.token_hash.in_(open_links[MAX_OPEN_LOGINS - 1:])))
    raw = secrets.token_urlsafe(32)
    session.add(WebLogin(token_hash=_hash(raw), user_id=user.id, expires_at=now + LOGIN_TTL))
    await session.flush()
    return raw


async def redeem_login(session: AsyncSession, raw: str) -> tuple[str, datetime] | None:
    """Mark the link used (atomically, so a link works once even under a race) and open a session."""
    if not raw or len(raw) > 200:
        return None
    now = _now()
    user_id = (await session.execute(
        update(WebLogin).where(WebLogin.token_hash == _hash(raw), WebLogin.used_at.is_(None),
                               WebLogin.expires_at > now)
        .values(used_at=now).returning(WebLogin.user_id))).scalar_one_or_none()
    if user_id is None:
        return None
    user = await session.get(User, user_id)
    if user is None or user.blocked:
        return None
    await session.execute(delete(WebSession).where(WebSession.user_id == user_id, WebSession.expires_at < now))
    token = secrets.token_urlsafe(32)
    expires = now + SESSION_TTL
    session.add(WebSession(token_hash=_hash(token), user_id=user_id, expires_at=expires, last_seen_at=now))
    await session.flush()
    return token, expires


async def user_for_session(session: AsyncSession, raw: str) -> User | None:
    if not raw or len(raw) > 200:
        return None
    row = (await session.execute(select(WebSession).where(
        WebSession.token_hash == _hash(raw), WebSession.expires_at > func.now()))).scalar_one_or_none()
    if row is None:
        return None
    user = await session.get(User, row.user_id)
    if user is None or user.blocked:
        return None
    row.last_seen_at = _now()
    return user


async def revoke_session(session: AsyncSession, raw: str) -> None:
    await session.execute(delete(WebSession).where(WebSession.token_hash == _hash(raw)))


async def revoke_all(session: AsyncSession, user_id: object) -> None:
    await session.execute(delete(WebSession).where(WebSession.user_id == user_id))
    await session.execute(delete(WebLogin).where(WebLogin.user_id == user_id))
