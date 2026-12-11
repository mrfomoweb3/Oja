"""Day 1 Telegram echo bot (spec §20): voice note in → transcript + parsed amounts
+ a TTS voice reply in the same language.

Uses long polling so it runs on a laptop with no public URL. The production
channel (oja/channels/telegram.py) uses the webhook (spec §5.1).

    cd apps/api && uv run python scripts/echo_bot.py
"""

from __future__ import annotations

import asyncio
import json
import sys
from pathlib import Path
from typing import Any

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from oja.config import ROOT, settings  # noqa: E402
from oja.language.audio import AudioRejected, to_wav16k  # noqa: E402
from oja.language.numbers import parse_amounts  # noqa: E402
from oja.language.speech import SpeechUnavailable, synthesize, tone_mark, transcribe  # noqa: E402

STATE = ROOT / "data/spike/out/echo_users.json"
LANG_BUTTONS = [("yo", "Yorùbá"), ("ha", "Hausa"), ("ig", "Igbo"), ("pcm", "Pidgin"), ("en", "English")]
# Spike-only strings. NATIVE-SPEAKER REVIEW before anything user-facing ships.
MSG = {
    "pick": "Yan harshe · Yàn èdè · Họrọ asụsụ · Choose language",
    "set": {"yo": "Ó dáa, a ó máa sọ Yorùbá.", "ha": "To, za mu yi magana da Hausa.",
            "ig": "Ọ dị mma, anyị ga-asụ Igbo.", "pcm": "Correct, we go dey yarn Pidgin.",
            "en": "Great, we'll speak English."},
    "resend": {"yo": "Ẹ jọ̀ọ́, ẹ tún fi ohùn ránṣẹ́ (sọ̀rọ̀ súnmọ́ fóònù).",
               "ha": "Don Allah a sake aiko da murya (ka yi magana kusa da waya).",
               "ig": "Biko zighachi olu ahụ (kwuo okwu nso na ekwentị).",
               "pcm": "Abeg send the voice note again (talk close to the phone).",
               "en": "Please resend the voice note (speak close to the phone)."},
    "type": {"yo": "Ohùn kò ṣiṣẹ́ báyìí, ẹ jọ̀ọ́ ẹ kọ ọ́.", "ha": "Murya ba ta aiki yanzu, don Allah a rubuta.",
             "ig": "Olu anaghị arụ ọrụ ugbu a, biko dee ya.", "pcm": "Voice no dey work now, abeg type am.",
             "en": "Voice isn't working right now, please type instead."},
}


def load_state() -> dict[str, str]:
    return json.loads(STATE.read_text()) if STATE.exists() else {}


def save_state(s: dict[str, str]) -> None:
    STATE.parent.mkdir(parents=True, exist_ok=True)
    STATE.write_text(json.dumps(s))


class Bot:
    def __init__(self, token: str):
        self.api = f"https://api.telegram.org/bot{token}"
        self.file_api = f"https://api.telegram.org/file/bot{token}"
        self.http = httpx.AsyncClient(timeout=70)
        self.langs = load_state()

    async def call(self, method: str, **kw: Any) -> Any:
        r = await self.http.post(f"{self.api}/{method}", **kw)
        data = r.json()
        if not data.get("ok"):
            print(f"[telegram] {method} failed: {data.get('description')}")
        return data.get("result")

    async def send(self, chat: int, text: str, **kw: Any) -> None:
        await self.call("sendMessage", json={"chat_id": chat, "text": text, **kw})

    async def send_voice(self, chat: int, ogg: bytes, caption: str | None = None) -> None:
        data = {"chat_id": str(chat)}
        if caption:
            data["caption"] = caption[:1000]
        await self.call("sendVoice", data=data, files={"voice": ("reply.ogg", ogg, "audio/ogg")})

    async def download(self, file_id: str) -> bytes:
        info = await self.call("getFile", json={"file_id": file_id})
        r = await self.http.get(f"{self.file_api}/{info['file_path']}")
        return r.content

    async def handle(self, upd: dict[str, Any]) -> None:
        if cq := upd.get("callback_query"):
            chat = cq["message"]["chat"]["id"]
            lang = cq["data"].split(":", 1)[1]
            self.langs[str(chat)] = lang
            save_state(self.langs)
            await self.call("answerCallbackQuery", json={"callback_query_id": cq["id"]})
            await self.send(chat, MSG["set"][lang])
            return
        msg = upd.get("message")
        if not msg:
            return
        chat = msg["chat"]["id"]
        lang = self.langs.get(str(chat))
        if msg.get("text", "").startswith("/start") or lang is None:
            kb = {"inline_keyboard": [[{"text": label, "callback_data": f"lang:{code}"}] for code, label in LANG_BUTTONS]}
            await self.send(chat, MSG["pick"], reply_markup=kb)
            return
        media = msg.get("voice") or msg.get("audio")
        if media:
            await self.call("sendChatAction", json={"chat_id": chat, "action": "typing"})
            try:
                wav, secs = await to_wav16k(await self.download(media["file_id"]))
                tr = await transcribe(wav, lang)
            except AudioRejected:
                await self.send(chat, MSG["resend"][lang])
                return
            except SpeechUnavailable as e:
                print(f"[stt] unavailable: {e}")
                await self.send(chat, MSG["type"][lang])
                return
            if not tr.text:
                await self.send(chat, MSG["resend"][lang])
                return
            text = tr.text
            marked = await tone_mark(text, lang) if lang == "yo" else text
            heard = marked
            stats = f"[{lang} · {secs:.1f}s audio · STT {tr.latency_ms} ms]"
        elif "text" in msg:
            heard = msg["text"]
            stats = f"[{lang} · text]"
        else:
            return
        found = parse_amounts(heard, lang)  # type: ignore[arg-type]
        amounts = ", ".join(f"{'₦' if c.kind == 'money' else ''}{c.value:,.0f}{'?' if c.ambiguous else ''}" for c in found) or "—"
        await self.send(chat, f"🗣 {heard}\n🔢 {amounts}\n{stats}")
        await self.call("sendChatAction", json={"chat_id": chat, "action": "record_voice"})
        try:
            ogg = await synthesize(heard, lang)
            await self.send_voice(chat, ogg)
        except SpeechUnavailable as e:
            print(f"[tts] failed, text only: {e}")

    async def run(self) -> None:
        me = await self.call("getMe")
        await self.call("deleteWebhook")
        print(f"echo bot @{me['username']} polling… (Ctrl-C to stop)")
        offset = 0
        while True:
            updates = await self.call("getUpdates", json={"offset": offset, "timeout": 50}) or []
            for u in updates:
                offset = u["update_id"] + 1
                try:
                    await self.handle(u)
                except Exception as e:  # keep the spike bot alive; log loudly
                    print(f"[error] update {u['update_id']}: {type(e).__name__}: {e}")


if __name__ == "__main__":
    token = settings().telegram_bot_token
    if not token:
        sys.exit("TELEGRAM_BOT_TOKEN is not set (put it in the repo-root .env)")
    asyncio.run(Bot(token).run())
