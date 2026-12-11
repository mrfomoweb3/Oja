"""Day 1 listening test (spec §6.8, §20): native vs trader number speech.

    cd apps/api && uv run python scripts/number_speech_test.py

Writes data/spike/out/numbers/{lang}_{style}_{amount}.ogg. A native speaker
listens and picks the clearer style per language; record the choice in
docs/spike.md and set NUMBER_SPEECH_STYLE_{YO,HA,IG} in .env.
"""

from __future__ import annotations

import asyncio
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from oja.config import ROOT  # noqa: E402
from oja.language.numbers import speakable  # noqa: E402
from oja.language.speech import synthesize  # noqa: E402

OUT = ROOT / "data/spike/out/numbers"
CARRIER = {
    "yo": "Ẹni tó fẹ́ rà á fẹ́ san {amt} fún àpò kan.",
    "ha": "Mai saye yana so ya biya {amt} kowane buhu.",
    "ig": "Onye na-azụ ya chọrọ ịkwụ {amt} otu akpa.",
}
AMOUNTS = ["₦32,500", "₦34,500", "₦30,000", "₦1,250,000"]


async def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for lang, carrier in CARRIER.items():
        for style in ("native", "trader"):
            for amt in AMOUNTS:
                text = speakable(carrier.format(amt=amt), lang, style)  # type: ignore[arg-type]
                path = OUT / f"{lang}_{style}_{amt.strip('₦').replace(',', '')}.ogg"
                try:
                    path.write_bytes(await synthesize(text, lang))
                    print(f"ok   {path.name}: {text}")
                except Exception as e:
                    print(f"FAIL {path.name}: {e}")


if __name__ == "__main__":
    asyncio.run(main())
