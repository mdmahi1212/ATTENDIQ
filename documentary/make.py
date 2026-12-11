"""Render the AttendIQ documentary (1920x1080, 30 fps): collage scenes + captions + voice + music + sound effects.

  python make.py                 full render -> AttendIQ_documentary.mp4
  python make.py --still door 4  one frame of a scene at t seconds -> preview_door_4.jpg
"""
from __future__ import annotations

import subprocess
import sys
import wave
from pathlib import Path

import cv2
import imageio_ffmpeg
import numpy as np

from engine import FPS, H, W, Spr, camera, caption_sprite, chunk, key_index, overlay, render_scene
from scenes import BUILD, LEAD, SHORT, TAIL, VOICE, voice_len, words
from script import SCENES

D = Path(__file__).parent
FF = imageio_ffmpeg.get_ffmpeg_exe()
SR = 44100
HOLD = 3.0
XF = 15 if SHORT else 8  # frames of cross-dissolve between scenes (the 1:30 cut felt rushed with hard-ish cuts)
CAP_Y = 880
KEYS = {"roll", "proxies", "classroom", "prove", "phones", "door", "room", "laptop", "face", "photo", "models",
        "present", "late", "five", "timeline", "video", "mqtt", "cloud", "rule", "liveness", "code", "waits",
        "still", "absent", "professor", "guess", "eight", "correct", "attendiq", "proof", "friend", "ai",
        "architecture", "layers", "supabase", "portals", "finalizes", "report", "verify"}
NO_CAPS_AFTER = {"result": "AttendIQ"}  # the title card says it


TARGET_S = 90.0  # the short cut is exactly 1:30 (user decision 2026-12-11)
HOLD_S = 1.2
DEMO = D / "assets" / "live_demo.mp4"  # the recorded live demo class, played as a scene (user request 2026-12-12)
DEMO_SPEED = 1.3  # silent screen recording: played faster so the whole documentary fits next to it


def demo_len() -> float:
    cap = cv2.VideoCapture(str(DEMO))
    n, fps = cap.get(cv2.CAP_PROP_FRAME_COUNT), cap.get(cv2.CAP_PROP_FPS)
    cap.release()
    return n / fps / DEMO_SPEED


class DemoScene:
    """The live demo clip: real footage instead of a collage. Its intro line is spoken over its first seconds."""
    sid, els = "demo", []

    def frames(self, n: int):
        cap = cv2.VideoCapture(str(DEMO))
        last = np.zeros((H, W, 3), np.uint8)
        pos = -1
        for i in range(n):
            want = int(i * DEMO_SPEED)
            ok = True
            while pos < want and ok:
                ok, fr = cap.read()
                pos += 1
            if ok:
                last = cv2.cvtColor(cv2.resize(fr, (W, H), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2RGB)
            yield last
        cap.release()


def durations() -> list[float]:
    if SHORT:
        # Spread the time left after the voice evenly as breathing room after each scene, to land on exactly 1:30.
        # The demo clip runs at its own length (no extra gap); the other scenes share what is left.
        talk = [s for s, _ in SCENES if s != "demo"]
        clip = demo_len() if len(talk) < len(SCENES) else 0.0
        base = sum(voice_len(s) for s in talk) + LEAD * len(talk) + clip + HOLD_S
        tail = (TARGET_S - base) / len(talk)
        if tail < 0.3:  # pauses shorter than this run the sentences together (2026-12-12)
            raise SystemExit(f"narration too long for {TARGET_S:.0f}s: {base:.1f}s before gaps (shorten or speed up)")
        d = [clip if s == "demo" else voice_len(s) + LEAD + tail for s, _ in SCENES]
        d[-1] += HOLD_S
        return d
    d = [voice_len(s) + LEAD + TAIL for s, _ in SCENES]
    d[-1] += HOLD
    return d


def captions(starts: list[float]) -> list[tuple[float, float, np.ndarray]]:
    out = []
    for (sid, _), s0 in zip(SCENES, starts):
        ws = words(sid)
        stop = next((w["t"] for w in ws if w["w"] == NO_CAPS_AFTER.get(sid)), 1e9)
        gs = [g for g in chunk(ws) if g[0]["t"] < stop]
        for i, g in enumerate(gs):
            a = s0 + LEAD + g[0]["t"]
            b = s0 + LEAD + g[-1]["t"] + g[-1]["d"] + 0.12
            if i + 1 < len(gs):
                b = min(b, s0 + LEAD + gs[i + 1][0]["t"])
            out.append((a, b, caption_sprite([w["w"] for w in g], key_index(g, KEYS))))
    return out


def sfx_track(scenes: list, starts: list[float], total: float) -> Path:
    rng = np.random.default_rng(5)
    n = int(total * SR)
    out = np.zeros(n, np.float32)

    def add(t: float, sig: np.ndarray, g: float) -> None:
        i = int(t * SR)
        if 0 <= i < n:
            m = min(n - i, len(sig))
            out[i:i + m] += sig[:m] * g

    tt = np.arange(int(0.5 * SR)) / SR
    thud = (np.sin(2 * np.pi * 70 * tt) * np.exp(-tt * 18) + 0.5 * rng.normal(0, 1, len(tt)) * np.exp(-tt * 60))
    paper_n = rng.normal(0, 1, int(0.35 * SR))
    paper_n = np.convolve(paper_n, np.ones(6) / 6, mode="same") * np.sin(np.linspace(0, np.pi, len(paper_n))) ** 2
    scr_n = rng.normal(0, 1, int(0.8 * SR)) * (0.6 + 0.4 * np.sin(np.linspace(0, 40, int(0.8 * SR))))
    scr_n = np.diff(scr_n, prepend=0) * np.sin(np.linspace(0, np.pi, len(scr_n)))
    for sc, s0 in zip(scenes, starts):
        for e in sc.els:
            if not isinstance(e, Spr) or e.t0 <= 0.2:
                continue
            if e.anim == "stamp":
                add(s0 + e.t0 + 0.17, thud, 0.55)
            elif e.anim in ("drop", "pop") or e.anim.startswith("slide"):
                add(s0 + e.t0, paper_n, 0.16)
            elif e.anim == "wipe":
                add(s0 + e.t0, scr_n[: int(e.dur * SR)], 0.05)
    out = np.tanh(out * 1.2) * 0.8
    p = D / "sfx.wav"
    with wave.open(str(p), "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes((out * 32767).astype(np.int16).tobytes())
    return p


def ff(args: list[str]) -> None:
    r = subprocess.run([FF, "-hide_banner", "-loglevel", "error", "-y", *args], capture_output=True, text=True)
    if r.returncode:
        print(r.stderr[-3000:])
        sys.exit(1)


def mix_audio(starts: list[float], total: float, sfx: Path) -> Path:
    subprocess.run([sys.executable, str(D / "music.py"), f"{total + 1:.1f}", str(D / "music.wav")], check=True)
    ins, fc, labels = [], [], []
    for k, (sid, _) in enumerate(SCENES):
        ins += ["-i", str(next(p for p in (VOICE / f"{sid}.wav", VOICE / f"{sid}.mp3") if p.exists()))]
        ms = int((starts[k] + LEAD) * 1000)
        fc.append(f"[{k}:a]aresample={SR},aformat=channel_layouts=stereo,adelay={ms}|{ms}[v{k}]")
        labels.append(f"[v{k}]")
    m, s = len(SCENES), len(SCENES) + 1
    ins += ["-i", str(D / "music.wav"), "-i", str(sfx)]
    fc.append(f"{''.join(labels)}amix=inputs={len(labels)}:normalize=0,apad=whole_dur={total:.3f},asplit=2[vx1][vx2]")
    # 1:30 cut: the music was fighting the voice (2026-12-12) - a third of the level, ducked harder, softer effects.
    mus_vol, duck, fx_vol = (0.11, "threshold=0.02:ratio=12:attack=40:release=700", 0.45) if SHORT else \
        (0.30, "threshold=0.03:ratio=6:attack=80:release=900", 1.0)
    fc.append(f"[{m}:a]atrim=0:{total:.3f},volume={mus_vol}[mus]")
    fc.append(f"[mus][vx2]sidechaincompress={duck}[duck]")
    fc.append(f"[{s}:a]aformat=channel_layouts=stereo,aresample={SR},volume={fx_vol}[fx]")
    fc.append(f"[vx1][duck][fx]amix=inputs=3:normalize=0,loudnorm=I=-16:TP=-2:LRA=11,aresample=48000,"
              f"atrim=0:{total:.3f}[aout]")
    g = D / "audio_graph.txt"
    g.write_text(";\n".join(fc), encoding="utf-8")
    out = D / "audio.m4a"
    ff([*ins, "-/filter_complex", str(g), "-map", "[aout]", "-c:a", "aac", "-b:a", "192k", str(out)])
    return out


def main() -> None:
    durs = durations()
    starts = list(np.cumsum([0.0, *durs[:-1]]))
    total = sum(durs)
    print(f"total {total:.1f}s")
    scenes = [DemoScene() if sid == "demo" else BUILD[sid](T) for (sid, _), T in zip(SCENES, durs)]
    if SHORT:  # same camera move in half the time looked rushed: halve it
        for sc in scenes:
            if isinstance(sc, DemoScene):
                continue
            sc.z = (sc.z[0], sc.z[0] + (sc.z[1] - sc.z[0]) * 0.5)
            sc.c1 = ((sc.c0[0] + sc.c1[0]) / 2, (sc.c0[1] + sc.c1[1]) / 2)
    caps = captions(starts)
    vid = D / "video_noaudio.mp4"
    enc = subprocess.Popen([FF, "-hide_banner", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24",
                            "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-", "-c:v", "libx264", "-preset", "slow",
                            "-crf", "20", "-pix_fmt", "yuv420p", str(vid)], stdin=subprocess.PIPE)
    assert enc.stdin
    prev = None
    gf = 0
    nfr = int(round(total * FPS))
    for k, sc in enumerate(scenes):
        last = None
        src = sc.frames(int(round(durs[k] * FPS))) if isinstance(sc, DemoScene) else render_scene(sc)
        for i, fr in enumerate(src):
            if gf >= nfr:
                break
            t = gf / FPS
            if prev is not None and i < XF:
                a = (i + 1) / (XF + 1)
                fr = (prev.astype(np.float32) * (1 - a) + fr.astype(np.float32) * a).astype(np.uint8)
            if k == 0 and t < 0.8:
                fr = (fr.astype(np.float32) * (t / 0.8)).astype(np.uint8)
            if t > total - 1.6:
                fr = (fr.astype(np.float32) * max(0.0, (total - t) / 1.6)).astype(np.uint8)
            for a0, b0, spr in caps:
                if a0 <= t < b0:
                    overlay(fr, spr, CAP_Y, min(1.0, (t - a0) / 0.07))
            enc.stdin.write(fr.tobytes())
            last = fr
            gf += 1
        prev = last
        print(f"  scene {sc.sid} done ({gf / FPS:.1f}s)", flush=True)
    enc.stdin.close()
    enc.wait()
    audio = mix_audio(starts, total, sfx_track(scenes, starts, total))
    out = D / ("AttendIQ_documentary_90s.mp4" if SHORT else "AttendIQ_documentary.mp4")
    ff(["-i", str(vid), "-i", str(audio), "-map", "0:v", "-map", "1:a", "-c:v", "copy", "-c:a", "copy",
        "-shortest", "-movflags", "+faststart", str(out)])
    print("done", out)


def still_frame(sid: str, t: float) -> None:
    T = dict(zip([s for s, _ in SCENES], durations()))[sid]
    sc = BUILD[sid](T)
    t = min(t, T - 0.01)
    board = sc.base.copy()
    for e in sc.els:
        e.draw(board, t)
    fr = camera(board, sc, t)
    cv2.imwrite(str(D / f"preview_{sid}.jpg"), cv2.cvtColor(fr, cv2.COLOR_RGB2BGR))


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--still":
        still_frame(sys.argv[2], float(sys.argv[3]))
    else:
        main()
