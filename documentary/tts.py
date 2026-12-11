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
# The 1:30 cut uses the same Andrew narrator in Microsoft's newer, more conversational model.
VOICE = "en-US-AndrewMultilingualNeural" if SHORT else "en-US-AndrewNeural"
RATE, PITCH = "-2%", "-8Hz"  # the multilingual model ignores rate: the short cut is sped up afterwards instead
TEMPO = float(os.environ.get("TTS_TEMPO", "1.08" if SHORT else "1"))  # atempo keeps the pitch; <= 1.1 sounds natural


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
    if TEMPO != 1:
        import subprocess

        import imageio_ffmpeg
        subprocess.run([imageio_ffmpeg.get_ffmpeg_exe(), "-hide_banner", "-loglevel", "error", "-y", "-i",
                        str(OUT / f"{sid}.mp3"), "-af", f"atempo={TEMPO}", "-ar", "44100", str(OUT / f"{sid}.wav")],
                       check=True)
        (OUT / f"{sid}.mp3").unlink()
        words = [{"t": w["t"] / TEMPO, "d": w["d"] / TEMPO, "w": w["w"]} for w in words]
    (OUT / f"{sid}.json").write_text(json.dumps(words), encoding="utf-8")
    print(sid, len(words), "words", f"{words[-1]['t'] + words[-1]['d']:.1f}s")


async def main() -> None:
    import sys
    only = set(sys.argv[1:])
    for sid, text in SCENES:
        if not only or sid in only:
            await one(sid, text)


asyncio.run(main())
