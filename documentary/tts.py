"""Generate the narration per scene with a Microsoft neural voice, plus word timings for captions."""
import asyncio
import json
import os
from pathlib import Path

import edge_tts

from script import SCENES

SHORT = os.environ.get("DOC_CUT") == "short"
OUT = Path(__file__).parent / ("voice_short" if SHORT else "voice")
OUT.mkdir(exist_ok=True)
# Both cuts: the original Andrew voice at its natural speed. (The newer multilingual model sped up with atempo
# sounded distorted to the team, 2026-12-12: never time-stretch the voice.)
# The 1:30 cut with the live demo needs a faster read: the voice itself speaks faster (still no time-stretch).
VOICE, RATE, PITCH = "en-US-AndrewNeural", ("+20%" if SHORT else "-2%"), "-8Hz"


async def one(sid: str, text: str) -> None:
    com = edge_tts.Communicate(text, VOICE, rate=RATE, pitch=PITCH, boundary="WordBoundary")
    audio = bytearray()
    words = []
    async for ch in com.stream():
        if ch["type"] == "audio":
            audio += ch["data"]
        elif ch["type"] == "WordBoundary":
            words.append({"t": ch["offset"] / 1e7, "d": ch["duration"] / 1e7, "w": ch["text"]})
    (OUT / f"{sid}.mp3").write_bytes(audio)
    (OUT / f"{sid}.json").write_text(json.dumps(words), encoding="utf-8")
    print(sid, len(words), "words", f"{words[-1]['t'] + words[-1]['d']:.1f}s")


async def main() -> None:
    import sys
    only = set(sys.argv[1:])
    for sid, text in SCENES:
        if not only or sid in only:
            await one(sid, text)


asyncio.run(main())
