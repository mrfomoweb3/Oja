from __future__ import annotations

from typing import Any

from oja.channels.base import ChannelUserRef, InboundEvent
from oja.channels.telegram import escape_markdown_v2, parse_update
from oja.language.i18n import missing
from oja.language.places import resolve, resolve_all_states
from oja.onboarding import Step, handle, is_done

NOW = "2026-12-12T10:00:00+01:00"
U = ChannelUserRef("telegram", "1")


def cmd(c: str, arg: str | None = None) -> InboundEvent:
    return InboundEvent("telegram", 1, U, "command", command=c, command_arg=arg)


def btn(d: str) -> InboundEvent:
    return InboundEvent("telegram", 1, U, "button", button_data=d)


def txt(s: str) -> InboundEvent:
    return InboundEvent("telegram", 1, U, "text", text=s)


def run(events: list[InboundEvent]) -> tuple[dict[str, Any], list[Step]]:
    state: dict[str, Any] | None = None
    steps = []
    for e in events:
        s = handle(state, e, NOW)
        steps.append(s)
        state = s.state
    assert state is not None
    return state, steps


def test_every_template_translated() -> None:
    assert missing() == []


def test_farmer_hausa_flow() -> None:
    state, steps = run([cmd("start", "farmer"), btn("lang:ha"), txt("Zaria"), txt("Musa"), btn("consent:yes")])
    assert is_done(state)
    final = steps[-1]
    assert final.completed
    assert final.user_updates["role"] == "farmer"
    assert final.user_updates["preferred_language"] == "ha"
    assert final.user_updates["state"] == "Kaduna"
    assert final.user_updates["display_name"] == "Musa"
    assert "An gama" in final.replies[-1].text  # Hausa reply, not English


def test_role_picked_when_no_start_arg() -> None:
    state, steps = run([cmd("start"), btn("lang:yo"), btn("role:shopper"), txt("Ìbàdàn"), btn("consent:yes")])
    assert is_done(state) and steps[-1].user_updates["state"] == "Oyo"
    assert steps[1].replies[0].buttons  # role buttons shown


def test_buyer_flow_parses_commodities_states_volume() -> None:
    state, steps = run([
        cmd("start", "buyer"), btn("lang:pcm"), btn("btype:aggregator"),
        txt("maize, beans and soya"), txt("I dey buy for Kaduna and Kano"), txt("fifty bags"),
        btn("pickup:yes"), btn("consent:yes"),
    ])
    final = steps[-1]
    assert is_done(state) and final.buyer is not None
    assert final.buyer["commodities"] == ["maize", "beans", "soybean"]
    assert set(final.buyer["states_served"]) == {"Kaduna", "Kano"}
    assert final.buyer["max_qty"] == 50 and final.buyer["can_pickup"] is True


def test_buyer_native_words() -> None:
    _, steps = run([cmd("start", "buyer"), btn("lang:yo"), btn("btype:trader"), txt("àgbàdo àti ẹ̀wà"),
                    txt("Ọ̀yọ́"), txt("ọgbọ̀n"), btn("pickup:no"), btn("consent:yes")])
    assert steps[-1].buyer == {"buyer_type": "trader", "commodities": ["maize", "beans"],
                               "states_served": ["Oyo"], "max_qty": 30, "can_pickup": False}


def test_vendor_flow() -> None:
    state, steps = run([cmd("vendor"), btn("lang:en"), txt("phones, laptops"), txt("Ikeja Lagos"),
                        txt("Ade Phones Ltd"), txt("@adephones"), txt("3"), btn("consent:yes")])
    assert is_done(state)
    assert steps[-1].vendor == {"categories": ["phones", "laptops"], "account_name": "Ade Phones Ltd",
                                "social_handle": "@adephones", "years_active": 3}


def test_unknown_location_retried_then_accepted() -> None:
    state, steps = run([cmd("start", "farmer"), btn("lang:en"), txt("Kpakungu-ville")])
    assert state["step"] == "location" and len(steps[-1].replies) == 2  # error + re-prompt
    s = handle(state, txt("Kpakungu-ville"), NOW)
    assert s.state["step"] == "name" and s.state["data"]["state"] is None


def test_bad_number_reprompts() -> None:
    state, _ = run([cmd("start", "buyer"), btn("lang:en"), btn("btype:trader"), txt("maize"), txt("Kano"),
                    txt("plenty")])
    assert state["step"] == "volume"


def test_consent_declined_resets() -> None:
    state, steps = run([cmd("start", "farmer"), btn("lang:ig"), txt("Nsukka"), btn("name:skip"),
                        btn("consent:no")])
    assert state["step"] is None and not steps[-1].completed
    assert "/start" in steps[-1].replies[0].text


def test_places() -> None:
    assert resolve("Mo wà ní Ogbomoso").state == "Oyo"  # type: ignore[union-attr]
    assert resolve("port harcourt").state == "Rivers"  # type: ignore[union-attr]
    assert set(resolve_all_states("Kaduna, Kano and Abuja")) == {"Kaduna", "Kano", "FCT"}


def test_parse_telegram_updates() -> None:
    v = parse_update({"update_id": 5, "message": {"message_id": 9, "chat": {"id": 42}, "from": {"first_name": "Ada"},
                                                  "voice": {"file_id": "F", "duration": 6, "file_size": 1000}}})
    assert v and v.kind == "voice" and v.media_ref == "F" and v.user.user_id == "42"
    c = parse_update({"update_id": 6, "message": {"message_id": 1, "chat": {"id": 42}, "text": "/start@OjaBot farmer"}})
    assert c and c.command == "start" and c.command_arg == "farmer"
    b = parse_update({"update_id": 7, "callback_query": {"id": "q", "data": "lang:yo", "from": {"id": 42},
                                                         "message": {"chat": {"id": 42}}}})
    assert b and b.kind == "button" and b.button_data == "lang:yo"
    loc = parse_update({"update_id": 8, "message": {"message_id": 2, "chat": {"id": 42},
                                                    "location": {"latitude": 11.1, "longitude": 7.7}}})
    assert loc and loc.kind == "location" and loc.lat == 11.1


def test_markdown_escape() -> None:
    assert escape_markdown_v2("₦30,000. (ok)!") == "₦30,000\\. \\(ok\\)\\!"


def test_telegram_contact_marks_own_card_only() -> None:
    from oja.channels.telegram import TelegramAdapter, parse_update

    def upd(contact_uid: int | None) -> dict[str, object]:
        return {"update_id": 9, "message": {"message_id": 1, "chat": {"id": 5}, "from": {"id": 5, "first_name": "A"},
                                            "contact": {"phone_number": "+2348000000000", "user_id": contact_uid}}}

    own, other, unknown = parse_update(upd(5)), parse_update(upd(6)), parse_update(upd(None))
    assert own and own.extra == {"contact": True, "own_contact": True} and own.text == "+2348000000000"
    assert other and other.extra["own_contact"] is False
    assert unknown and unknown.extra["own_contact"] is False
    from oja.channels.base import Reply

    assert TelegramAdapter._markup(Reply("x", request_contact=True)) == {
        "keyboard": [[{"text": "📞", "request_contact": True}]], "resize_keyboard": True, "one_time_keyboard": True}
