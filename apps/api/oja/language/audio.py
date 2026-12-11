"""ffmpeg helpers (spec §6.2, §6.10). Uses the system ffmpeg binary via subprocess."""

from __future__ import annotations

import asyncio
import json

MIN_SECONDS, MAX_SECONDS = 0.5, 120.0
MAX_BYTES = 5 * 1024 * 1024


class AudioRejected(Exception):
    def __init__(self, reason: str):
        super().__init__(reason)
        self.reason = reason  # "too_short" | "too_long" | "too_large" | "unreadable"


async def _run(args: list[str], data: bytes) -> bytes:
    proc = await asyncio.create_subprocess_exec(
        *args, stdin=asyncio.subprocess.PIPE, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE
    )
    out, err = await proc.communicate(data)
    if proc.returncode != 0:
        raise AudioRejected("unreadable")
    return out


async def duration_seconds(data: bytes) -> float:
    out = await _run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", "-i", "pipe:0"], data
    )
    try:
        return float(json.loads(out)["format"]["duration"])
    except (KeyError, ValueError):
        # OGG piped to ffprobe may lack a duration; decode and count samples instead
        pcm = await _run(["ffmpeg", "-v", "error", "-i", "pipe:0", "-f", "s16le", "-ac", "1", "-ar", "16000", "pipe:1"], data)
        return len(pcm) / 32000


async def to_wav16k(data: bytes) -> tuple[bytes, float]:
    """Any input -> WAV 16 kHz mono, loudness-normalised, edges trimmed. Returns (wav, seconds)."""
    if len(data) > MAX_BYTES:
        raise AudioRejected("too_large")
    wav = await _run(
        [
            "ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", "16000",
            "-af", "silenceremove=start_periods=1:start_threshold=-50dB,"
                   "areverse,silenceremove=start_periods=1:start_threshold=-50dB,areverse,"
                   "loudnorm=I=-23:TP=-2:LRA=11",
            "-f", "wav", "pipe:1",
        ],
        data,
    )
    seconds = max(0.0, (len(wav) - 44) / 32000)
    if seconds < MIN_SECONDS:
        raise AudioRejected("too_short")
    if seconds > MAX_SECONDS:
        raise AudioRejected("too_long")
    return wav, seconds


async def to_telegram_voice(data: bytes) -> bytes:
    """Re-mux/encode to OGG/Opus mono 48 kHz, which Telegram plays as a voice note."""
    return await _run(
        ["ffmpeg", "-v", "error", "-i", "pipe:0", "-ac", "1", "-ar", "48000", "-c:a", "libopus",
         "-b:a", "32k", "-f", "ogg", "pipe:1"],
        data,
    )
