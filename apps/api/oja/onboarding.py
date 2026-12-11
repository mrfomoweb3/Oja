"""Onboarding for every role (spec §3.2–3.4) as a pure state machine.

handle(state, event) -> Step. The caller persists `state` in users.onboarding and
applies `user_updates` / `buyer` / `vendor` to the DB. No I/O here, so every
path is unit-tested.

Flows (after language + role):
  farmer : location → name → consent
  shopper: location → consent
  buyer  : buyer_type → commodities → states → volume → pickup → consent
  vendor : categories → location → account_name → social → years → consent
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from typing import Any

from .channels.base import Button, InboundEvent, Reply
from .language.i18n import LANGS, t
from .language.lexicon import commodities
from .language.numbers import parse_amounts
from .language.places import resolve, resolve_all_states

ROLES = ("farmer", "buyer", "shopper", "vendor")
START_ARG_ROLE = {"farmer": "farmer", "buyer": "buyer", "vendor": "vendor", "shop": "shopper", "shopper": "shopper"}
BUYER_TYPES = ("aggregator", "processor", "restaurant", "trader", "other")
FLOWS: dict[str, list[str]] = {
    "farmer": ["location", "name", "consent"],
    "shopper": ["location", "consent"],
    "buyer": ["buyer_type", "commodities", "states", "volume", "pickup", "consent"],
    "vendor": ["categories", "location", "account_name", "social", "years", "consent"],
}


@dataclass
class Step:
    state: dict[str, Any]
    replies: list[Reply] = field(default_factory=list)
    user_updates: dict[str, Any] = field(default_factory=dict)
    buyer: dict[str, Any] | None = None
    vendor: dict[str, Any] | None = None
    completed: bool = False


def is_done(state: dict[str, Any]) -> bool:
    return state.get("step") == "done"


def _lang(state: dict[str, Any]) -> str:
    return str(state.get("lang") or "en")


def _yes_no(lang: str, key: str) -> list[list[Button]]:
    return [[Button(t("answer_yes", lang), f"{key}:yes"), Button(t("answer_no", lang), f"{key}:no")]]


def prompt(step: str, lang: str) -> Reply:
    if step == "lang":
        return Reply(t("choose_language", lang),
                     buttons=[[Button(t("language_label", lg), f"lang:{lg}")] for lg in LANGS])
    if step == "role":
        return Reply(t("choose_role", lang), buttons=[[Button(t(f"role_{r}", lang), f"role:{r}")] for r in ROLES])
    if step == "location":
        return Reply(t("ask_location", lang), request_location=True)
    if step == "name":
        return Reply(t("ask_name", lang), buttons=[[Button(t("skip", lang), "name:skip")]])
    if step == "consent":
        return Reply(t("consent_notice", lang), buttons=[[Button(t("consent_agree", lang), "consent:yes"),
                                                          Button(t("answer_no", lang), "consent:no")]])
    if step == "buyer_type":
        return Reply(t("ask_buyer_type", lang),
                     buttons=[[Button(t(f"buyer_{b}", lang), f"btype:{b}")] for b in BUYER_TYPES])
    if step == "pickup":
        return Reply(t("ask_pickup", lang), buttons=_yes_no(lang, "pickup"))
    key = {"commodities": "ask_commodities", "states": "ask_states", "volume": "ask_volume",
           "categories": "ask_categories", "account_name": "ask_account_name", "social": "ask_social",
           "years": "ask_years"}[step]
    return Reply(t(key, lang))


def start(event: InboundEvent, previous: dict[str, Any] | None = None) -> Step:
    role = START_ARG_ROLE.get((event.command_arg or "").lower())
    if event.command == "shop":
        role = "shopper"
    elif event.command == "vendor":
        role = "vendor"
    lang = (previous or {}).get("lang") or "en"
    state: dict[str, Any] = {"step": "lang", "lang": lang, "intended_role": role, "data": {}, "retries": 0}
    return Step(state, [prompt("lang", lang)])


def _advance(state: dict[str, Any], step: Step) -> Step:
    """Move to the next step in the role's flow and append its prompt."""
    flow = FLOWS[state["role"]]
    cur = state["step"]
    nxt = flow[flow.index(cur) + 1] if cur in flow and flow.index(cur) + 1 < len(flow) else None
    if cur not in flow:
        nxt = flow[0]
    state["step"] = nxt
    state["retries"] = 0
    if nxt:
        step.replies.append(prompt(nxt, _lang(state)))
    return step


def _again(state: dict[str, Any], step: Step, error_key: str | None = None) -> Step:
    state["retries"] = int(state.get("retries", 0)) + 1
    lang = _lang(state)
    if error_key:
        step.replies.append(Reply(t(error_key, lang)))
    step.replies.append(prompt(state["step"], lang))
    return step


def _finish(state: dict[str, Any], step: Step, now_iso: str) -> Step:
    role, lang, d = state["role"], _lang(state), state["data"]
    state["step"] = "done"
    step.completed = True
    step.user_updates.update({
        "role": role, "preferred_language": lang, "consent_at": now_iso,
        "display_name": d.get("name"), "location_text": d.get("location_text"), "state": d.get("state"),
        "lat": d.get("lat"), "lng": d.get("lng"),
    })
    if role == "buyer":
        step.buyer = {
            "buyer_type": d.get("buyer_type"), "commodities": d.get("commodities", []),
            "states_served": d.get("states", []), "max_qty": d.get("volume"),
            "can_pickup": d.get("pickup", True),
        }
    if role == "vendor":
        step.vendor = {
            "categories": d.get("categories", []), "account_name": d.get("account_name"),
            "social_handle": d.get("social"), "years_active": d.get("years"),
        }
    step.replies.append(Reply(t(f"done_{role}", lang), remove_keyboard=True))
    return step


def _number(text: str, lang: str) -> float | None:
    vals = [c.value for c in parse_amounts(text, lang)]  # type: ignore[arg-type]
    return vals[0] if vals else None


def handle(state: dict[str, Any] | None, ev: InboundEvent, now_iso: str) -> Step:
    if ev.kind == "command" and ev.command in ("start", "shop", "vendor"):
        return start(ev, state)
    if not state or state.get("step") in (None, "done"):
        return start(ev, state)

    state = {**state, "data": dict(state.get("data") or {})}
    step = Step(state)
    lang = _lang(state)
    cur = state["step"]
    d = state["data"]
    btn = ev.button_data or ""
    text = (ev.text or "").strip()

    if cur == "lang":
        if btn.startswith("lang:") and btn[5:] in LANGS:
            state["lang"] = btn[5:]
            step.user_updates["preferred_language"] = btn[5:]
            if state.get("intended_role"):
                state["role"] = state["intended_role"]
                step.user_updates["role"] = state["role"]
                return _advance(state, step)
            state["step"] = "role"
            step.replies.append(prompt("role", state["lang"]))
            return step
        return _again(state, step)

    if cur == "role":
        if btn.startswith("role:") and btn[5:] in ROLES:
            state["role"] = btn[5:]
            step.user_updates["role"] = state["role"]
            return _advance(state, step)
        return _again(state, step)

    if cur == "location":
        if ev.kind == "location" and ev.lat is not None:
            d.update(lat=ev.lat, lng=ev.lng, location_text="📍")
            return _advance(state, step)
        if text:
            place = resolve(text)
            if place or int(state.get("retries", 0)) >= 1:  # accept unknown places on the 2nd try
                d.update(location_text=text, state=place.state if place else None)
                return _advance(state, step)
            return _again(state, step, "location_unknown")
        return _again(state, step)

    if cur == "name":
        if btn == "name:skip":
            return _advance(state, step)
        if text:
            d["name"] = text[:60]
            return _advance(state, step)
        return _again(state, step)

    if cur == "consent":
        if btn == "consent:yes":
            return _finish(state, step, now_iso)
        if btn == "consent:no":
            step.state = {"step": None, "lang": lang}
            step.replies.append(Reply(t("consent_declined", lang), remove_keyboard=True))
            return step
        return _again(state, step)

    if cur == "buyer_type":
        if btn.startswith("btype:") and btn[6:] in BUYER_TYPES:
            d["buyer_type"] = btn[6:]
            return _advance(state, step)
        return _again(state, step)

    if cur == "commodities":
        ids = list(dict.fromkeys(h.canonical_id for h in commodities().find(text)))
        if ids:
            d["commodities"] = ids
            return _advance(state, step)
        return _again(state, step, "commodities_unknown")

    if cur == "states":
        found = resolve_all_states(text)
        if found:
            d["states"] = found
            return _advance(state, step)
        return _again(state, step, "location_unknown")

    if cur in ("volume", "years"):
        n = _number(text, lang)
        if n is not None:
            d[cur] = n
            return _advance(state, step)
        return _again(state, step, "not_a_number")

    if cur == "pickup":
        if btn in ("pickup:yes", "pickup:no"):
            d["pickup"] = btn == "pickup:yes"
            return _advance(state, step)
        return _again(state, step)

    if cur == "categories":
        cats = [c.strip().lower() for c in re.split(r",|/|\band\b|\bati\b|\bda\b|\bna\b", text) if c.strip()]
        if cats:
            d["categories"] = cats[:10]
            return _advance(state, step)
        return _again(state, step)

    if cur in ("account_name", "social"):
        if text:
            d[cur] = text[:80]
            return _advance(state, step)
        return _again(state, step)

    return _again(state, step)
