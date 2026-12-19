"""Profile commands for signed-up users: /profile, /web, /language, /help (+ their buttons).

handle_command / handle_button return the replies, or None when the event isn't theirs.
Editing the rest of a profile happens on the web (/me), reached through a /web sign-in link.
"""

from __future__ import annotations

from sqlalchemy.ext.asyncio import AsyncSession

from . import accounts
from .agent.voice import ALWAYS_VOICE_ROLES
from .channels.base import Button, InboundEvent, Reply
from .config import settings
from .db.models import BuyerProfile, User, VendorProfile
from .language.i18n import LANGS, t
from .language.lexicon import commodities

COMMANDS = ("profile", "web", "language", "prices", "help")


def commodity_label(cid: str, lang: str) -> str:
    terms = commodities().terms(cid, lang) or commodities().terms(cid, "en")
    return terms[0] if terms else cid.replace("_", " ")


def web_base() -> str:
    s = settings()
    return (s.web_base_url or "").rstrip("/")


async def summary(session: AsyncSession, user: User) -> Reply:
    lang = user.preferred_language
    lines = [t("profile_title", lang), ""]
    if user.display_name:
        lines.append(f"👤 {user.display_name}")
    lines.append(t(f"role_{user.role}", lang) if user.role in ("farmer", "buyer", "shopper", "vendor") else user.role)
    lines.append(f"🗣️ {t('language_label', user.preferred_language)}")
    if user.location_text and user.location_text != "📍":
        lines.append(f"📍 {user.location_text}" + (f", {user.state}" if user.state and user.state not in
                                                    user.location_text else ""))
    elif user.state or user.lat is not None:
        lines.append(f"📍 {user.state or '✓'}")
    if user.role == "buyer" and (bp := await session.get(BuyerProfile, user.id)) is not None:
        if bp.commodities:
            lines.append("🌾 " + ", ".join(commodity_label(c, lang) for c in bp.commodities))
        if bp.states_served:
            lines.append("🗺️ " + ", ".join(bp.states_served))
        lines.append(t("profile_pickup_yes" if bp.can_pickup else "profile_pickup_no", lang))
    if user.role == "vendor" and (vp := await session.get(VendorProfile, user.id)) is not None:
        if vp.categories:
            lines.append("🏷️ " + ", ".join(vp.categories))
        if vp.social_handle:
            lines.append(f"🔗 {vp.social_handle}")
    voice_on = user.role in ALWAYS_VOICE_ROLES or user.prefers_voice
    lines.append(t("profile_voice_on" if voice_on else "profile_voice_off", lang))
    lines += ["", t("profile_hint", lang)]
    buttons = [[Button(t("btn_change_language", lang), "profile:language")]]
    if web_base():
        buttons.append([Button(t("btn_open_web", lang), "profile:web")])
    return Reply("\n".join(lines), buttons=buttons)


def language_picker(lang: str) -> Reply:
    return Reply(t("choose_language", lang),
                 buttons=[[Button(t("language_label", lg), f"setlang:{lg}")] for lg in LANGS])


async def web_link(session: AsyncSession, user: User) -> Reply:
    lang = user.preferred_language
    base = web_base()
    if not base:
        return Reply(t("web_unavailable", lang))
    raw = await accounts.issue_login(session, user)
    minutes = int(accounts.LOGIN_TTL.total_seconds() // 60)
    return Reply(t("web_link", lang, url=f"{base}/signin#{raw}", minutes=minutes), no_preview=True)


async def handle_command(session: AsyncSession, user: User, ev: InboundEvent) -> list[Reply] | None:
    if ev.kind != "command" or ev.command not in COMMANDS:
        return None
    lang = user.preferred_language
    if ev.command == "profile":
        return [await summary(session, user)]
    if ev.command == "web":
        return [await web_link(session, user)]
    if ev.command == "language":
        return [language_picker(lang)]
    if ev.command == "prices":
        return [await prices(session, user)]
    return [Reply(t("help_text", lang))]


async def prices(session: AsyncSession, user: User) -> Reply:
    """Ọjà deal prices + NBS shop prices (labelled, dated), with a per-kg bar chart."""
    from .market.prices import prices_chart, prices_text
    from .market.rates import market_rates

    lang = user.preferred_language
    rates = await market_rates(session, user.state)
    return Reply(prices_text(rates, lang, user.state), photo=prices_chart(rates, lang, None))


async def handle_button(session: AsyncSession, user: User, data: str) -> list[Reply] | None:
    if data == "profile:language":
        return [language_picker(user.preferred_language)]
    if data == "profile:web":
        return [await web_link(session, user)]
    if data.startswith("setlang:") and data[8:] in LANGS:
        user.preferred_language = data[8:]
        state = dict(user.onboarding or {})
        state["lang"], state["lang_streak"] = data[8:], {}
        user.onboarding = state
        await session.flush()
        return [Reply(t("lang_switched", user.preferred_language))]
    return None
