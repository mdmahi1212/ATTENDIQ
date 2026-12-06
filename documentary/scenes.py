"""The ten scenes of the AttendIQ documentary, each a collage that builds up in sync with the narration."""
from __future__ import annotations

import json
import math
from pathlib import Path

import cv2
import numpy as np

from collage import (BLUE, GREEN, RED, TYPE, PhotoFrame, checkmark, circle_scribble, hand, ink_path, paper, photo,
                     place, stamp, tag, text_card)
from engine import BH, BW, Glow, Scene, Spr, Str
import props as P

D = Path(__file__).parent
LEAD, TAIL = 0.45, 0.6
SCR = D / "assets"
VID = {"door": str(D.parent / "demo/videos/door.mp4"), "room": str(D.parent / "demo/videos/room.MOV"),
       "lgate": str(SCR / "live_gate.mp4"), "lroom": str(SCR / "live_inside.mp4")}
ORANGE = (196, 84, 18)


def words(sid: str) -> list[dict]:
    return json.loads((D / "voice" / f"{sid}.json").read_text(encoding="utf-8"))


def voice_len(sid: str) -> float:
    w = words(sid)
    return w[-1]["t"] + w[-1]["d"]


def at(sid: str):
    ws = words(sid)

    def f(word: str, n: int = 0) -> float:
        hits = [w["t"] for w in ws if w["w"].lower().strip(".,?!:’'") == word.lower()]
        if len(hits) <= n:
            raise KeyError(f"{sid}: '{word}' #{n}")
        return hits[n] + LEAD
    return f


def frames(src: str, start: float, dur: float, maxw: int = 960) -> tuple[list[np.ndarray], float]:
    cap = cv2.VideoCapture(VID[src])
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    cap.set(cv2.CAP_PROP_POS_MSEC, start * 1000)
    out = []
    for _ in range(int(dur * fps) + 1):
        ok, fr = cap.read()
        if not ok:
            break
        if fr.shape[1] > maxw:
            fr = cv2.resize(fr, (maxw, int(fr.shape[0] * maxw / fr.shape[1])), interpolation=cv2.INTER_AREA)
        out.append(cv2.cvtColor(fr, cv2.COLOR_BGR2RGB))
    cap.release()
    return out, fps


def still(src: str, t: float) -> np.ndarray:
    return frames(src, t, 0.01, 1920)[0][0]


def img(path: str) -> np.ndarray:
    return cv2.cvtColor(cv2.imread(path), cv2.COLOR_BGR2RGB)


def live_photo(src: str, start: float, dur: float, w: int, h: int, seed: int, **kw: object):
    fr, fps = frames(src, start, dur)
    pf = PhotoFrame(w, h, seed, **kw)  # type: ignore[arg-type]
    memo: dict[int, np.ndarray] = {}

    def f(tt: float) -> np.ndarray:
        i = min(len(fr) - 1, max(0, int(tt * fps)))
        if i not in memo:
            memo.clear()
            memo[i] = pf.frame(fr[i])
        return memo[i]
    return f


def board(seed: int, under: list[tuple[np.ndarray, float, float, float]]) -> np.ndarray:
    b = paper(BW, BH, seed)
    for spr, x, y, r in under:
        place(b, spr, x, y, 1.0, r, 0.92)
    return b


def face_crop() -> np.ndarray:
    f = still("lgate", 125)
    return f[150:390, 290:490]


def file_tag(n: int, name: str) -> Spr:
    return Spr(tag(f"FILE {n:02d}  ·  {name}", 900 + n, 30), 250, 120, 0.15, "slide_l", rot=-2)


# ---------------------------------------------------------------- scenes

def s_hook(T: float) -> Scene:
    w = at("hook")
    base = board(11, [(P.newspaper(680, 860, 1, "THE DAILY\nROLL CALL", "Names, hands, ticks and guesses"), 330, 430, -7),
                      (P.graph_paper(620, 700, 2), 930, 1640, 9), (P.newspaper(560, 700, 3, "WHO SIGNED\nFOR WHOM?"), 260, 1700, 5)])
    led = P.ledger(760, 4)
    els = [
        Spr(led, 560, 1000, 0.1, "drop", rot=-3),
        Spr(photo(img(str(SCR / "room_end.jpg")), 440, 290, 5, mode="bw"), 900, 390, w("ritual") - 0.3, "drop", rot=7),
        Spr(stamp("ROLL CALL", RED, 64, 6), 880, 600, w("roll"), "stamp", rot=-11),
        Spr(hand("here!", 64, BLUE), 990, 840, w("Hands"), "wipe", rot=-8),
        Spr(hand("present, sir!", 54, BLUE), 940, 960, w("raised"), "wipe", rot=-4),
        Spr(circle_scribble(330, 92, seed=1), 345, 1300, w("friend"), "wipe", rot=-3),
        Spr(photo(P.silhouette(300, 360, 7), 250, 300, 7, mode="bw"), 930, 1190, w("answers"), "drop", rot=6),
        Str([(500, 1290), (840, 1160)], w("answers") + 0.25, 0.7),
        Spr(stamp("PROXY?", RED, 96, 8), 870, 1400, w("never"), "stamp", rot=-10),
    ]
    return Scene("hook", base, els, T, (1.0, 1.08), (594, 1056), (620, 1120))


def s_question(T: float) -> Scene:
    w = at("question")
    base = board(12, [(P.graph_paper(1000, 1300, 21), 594, 1000, 2), (P.newspaper(520, 640, 22, "CLASS\nTIME LOST"), 920, 1720, -6)])
    card = text_card(["WHAT IF", "A CLASSROOM", "COULD TAKE", "ATTENDANCE", "BY ITSELF?"], 800, 23, TYPE(72), align="center",
                     lh=1.25)
    els = [
        Spr(card, 594, 880, 0.1, "drop", rot=-1.5),
        Str([(594, 470), (594, 470)], 0.5, 0.1),
        Spr(ink_path([(0, 0), (160, 8), (330, 2), (460, 10)], RED, 9), 600, 1240, w("itself"), "wipe", rot=-1),
        Spr(stamp("...AND PROVE IT.", RED, 92, 24), 650, 1430, w("prove"), "stamp", rot=-7),
    ]
    return Scene("question", base, els, T, (1.0, 1.1), (594, 1056), (594, 1020))


def s_phones(T: float) -> Scene:
    w = at("phones")
    base = board(13, [(P.newspaper(560, 700, 31, "TWO PHONES,\nONE LAPTOP"), 900, 1760, 5)])
    fp, pts = P.floorplan(1020, 1320, 32)
    c = (594, 860)

    def tb(p: tuple[float, float]) -> tuple[float, float]:
        return c[0] + p[0] - 510, c[1] + p[1] - 660
    door, front, lap = tb(pts["door"]), tb(pts["front"]), tb(pts["laptop"])
    p1 = (door[0] + 120, door[1] - 30)
    p2 = (front[0] - 20, front[1] + 150)
    lp = (lap[0] - 120, lap[1] - 80)
    els = [
        Spr(fp, *c, 0.0, "none"),
        file_tag(1, "THE SETUP"),
        Spr(P.phone(150, still("lgate", 1)), *p1, w("One", 0), "drop", rot=-6),
        Spr(tag("PHONE 1 · DOOR CAMERA", 301, 26), p1[0] + 160, p1[1] + 190, w("door"), "fade", rot=-3),
        Spr(P.phone(150, still("room", 40)), *p2, w("One", 1), "drop", rot=5),
        Spr(tag("PHONE 2 · ROOM CAMERA", 302, 26), p2[0] - 40, p2[1] + 200, w("room"), "fade", rot=2),
        Spr(P.laptop(330, still("lroom", 32)), *lp, w("laptop"), "drop", rot=-3),
        Str([(p1[0] + 40, p1[1]), (lp[0] - 60, lp[1])], w("between") - 0.2, 0.7),
        Str([(p2[0], p2[1] + 60), (lp[0], lp[1] - 60)], w("between"), 0.7),
        Spr(tag("EDGE LAPTOP · GPU AI", 303, 26), lp[0] - 40, lp[1] + 170, w("running"), "fade", rot=-2),
        Glow(lp[0], lp[1], 260, w("AI") - 0.2),
    ]
    return Scene("phones", base, els, T, (1.0, 1.06), (594, 1000), (650, 1060))


def s_door(T: float) -> Scene:
    w = at("door")
    base = board(14, [(P.newspaper(600, 760, 41, "WHO WALKED\nIN TODAY?"), 860, 1650, 6), (P.graph_paper(560, 600, 42), 250, 1800, -5)])
    face = face_crop()
    chk = text_card(["REAL FACE, NOT A PHOTO", "WHICH STUDENT?", "TWO MODELS AGREE"], 600, 43, TYPE(32))
    cx, cy = 800, 1160
    els = [
        file_tag(2, "THE DOOR"),
        Spr(None, 594, 580, 0.1, "drop", rot=-2, live=live_photo("lgate", 118.0, T + 1, 860, 484, 44)),
        Spr(photo(face, 210, 252, 45, mode="bw"), 240, 1150, w("Which") - 0.3, "drop", rot=-6),
        Spr(chk, cx, cy, w("Real") - 0.2, "drop", rot=2),
        Spr(checkmark(44), cx + 250, cy - 44, w("photo"), "wipe", dur=0.3),
        Spr(checkmark(44), cx + 250, cy - 2, w("student"), "wipe", dur=0.3),
        Spr(checkmark(44), cx + 250, cy + 40, w("agree"), "wipe", dur=0.3),
        Spr(tag("buffalo_l", 46, 28), 200, 1420, w("Two") - 0.1, "fade", rot=-4),
        Spr(tag("glintr100", 47, 28), 470, 1450, w("models"), "fade", rot=3),
        Str([(200, 1400), (240, 1260)], w("models") + 0.1, 0.5),
        Str([(470, 1430), (300, 1250)], w("agree") - 0.2, 0.5),
        Spr(stamp("PRESENT", GREEN, 86, 48), 830, 1400, w("present"), "stamp", rot=-8),
        Spr(stamp("LATE", ORANGE, 86, 49), 980, 1530, w("late"), "stamp", rot=7),
    ]
    return Scene("door", base, els, T, (1.0, 1.07), (594, 980), (594, 1060))


def s_room(T: float) -> Scene:
    w = at("room")
    base = board(15, [(P.graph_paper(1000, 600, 51), 594, 1700, -3)])
    fr = [still("room", t) for t in (40, 45, 50, 55)]
    els = [
        file_tag(3, "THE ROOM"),
        Spr(None, 594, 560, 0.05, "drop", rot=2, live=live_photo("lroom", 32.0, T + 1, 880, 495, 52)),
        Spr(P.film_strip(fr, ["+0 s", "+5 s", "+10 s", "+15 s"], 226), 594, 1040, w("every") - 0.3, "slide_r", rot=-2),
        Spr(photo(img(str(SCR / "room_timeline.jpg"))[:672], 760, 342, 54, tapes=2), 520, 1480, w("timeline") - 0.2, "drop", rot=3),
        Spr(stamp("EVERY 5 SECONDS", RED, 64, 53), 780, 1250, w("seconds"), "stamp", rot=-6),
        Spr(hand("who is really there?", 54, BLUE), 830, 215, w("really") - 0.2, "wipe", rot=-4),
    ]
    return Scene("room", base, els, T, (1.0, 1.06), (594, 900), (594, 1080))


def s_cloud(T: float) -> Scene:
    w = at("cloud")
    base = board(16, [(P.newspaper(600, 760, 61, "PRIVACY\nBY DESIGN", "Faces stay in the room"), 300, 520, -6),
                      (P.graph_paper(560, 640, 62), 930, 1700, 6)])
    a, b = (500, 1150), (780, 640)

    def path(k: int):
        def f(tt: float) -> tuple[float, float]:
            u = (tt / 1.5) % 1.0
            u = u * u * (3 - 2 * u)
            return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u + 4 * 0.05 * 590 * u * (1 - u)
        return f
    t_env = w("events")
    els = [
        file_tag(4, "THE CLOUD"),
        Spr(photo(img(str(SCR / "room_end.jpg")), 500, 300, 63), 340, 1290, 0.1, "drop", rot=-4),
        Spr(tag("CLASSROOM  +  EDGE LAPTOP", 64, 26), 340, 1500, 0.4, "fade", rot=-2),
        Spr(stamp("NO VIDEO\nLEAVES THE ROOM", RED, 58, 65), 380, 900, w("leaves"), "stamp", rot=-8),
        Spr(P.cloud_note(500, 66), 860, 470, 0.3, "drop", rot=4),
        Str([a, b], w("travel") - 0.3, 0.8, sag=0.05),
        Spr(tag("MQTT", 67, 34), 760, 920, w("MQTT"), "stamp", rot=6),
        Spr(text_card(["RULE ENGINE", "thinks every minute"], 440, 68, TYPE(30)), 880, 1320, w("rule") - 0.1, "drop", rot=3),
        Spr(P.gear(80), 960, 1120, w("rule") - 0.3, "pop", spin=-40),
        *[Spr(P.envelope(96), 0, 0, t_env + k * 0.5, "fade", dur=0.2, path=path(k)) for k in range(3)],
        Glow(860, 450, 300, w("cloud")),
    ]
    return Scene("cloud", base, els, T, (1.0, 1.06), (594, 1000), (620, 960))


def s_verify(T: float) -> Scene:
    w = at("verify")
    base = board(17, [(P.newspaper(620, 780, 71, "VERIFY\nNOW", "A push to every unmarked student"), 960, 1930, 6),
                      (P.graph_paper(560, 700, 72), 240, 1850, -4)])
    face = face_crop()
    scr = [P.app_screen(560, 1150, k, face) for k in range(3)]
    ph = [P.phone(420, s) for s in scr]
    t1, t2 = w("liveness"), w("code")
    els = [
        file_tag(5, "PROOF ON THE PHONE"),
        Spr(hand("count ≠ marked", 58, RED), 820, 250, w("numbers") - 0.2, "wipe", rot=-5),
        Spr(stamp("FACE", RED, 64, 73), 200, 700, w("face"), "stamp", rot=-9),
        Spr(stamp("LIVENESS", RED, 58, 74), 990, 880, t1, "stamp", rot=8),
        Spr(stamp("ROOM CODE", RED, 58, 75), 215, 1180, t2, "stamp", rot=-6),
        Spr(stamp("VERIFIED", GREEN, 104, 76), 600, 1460, T - 1.25, "stamp", rot=-6),
        Spr(None, 594, 900, 0.1, "drop", rot=-2, live=lambda tt: ph[0] if tt + 0.1 < t1 else ph[1] if tt + 0.1 < t2 else ph[2]),
    ]
    return Scene("verify", base, els, T, (1.0, 1.06), (594, 980), (594, 1020))


def s_exit(T: float) -> Scene:
    w = at("exit")
    base = board(18, [(P.graph_paper(1000, 640, 81), 594, 1720, 3)])
    els = [
        file_tag(6, "LEAVING"),
        Spr(None, 594, 580, 0.05, "drop", rot=-2, live=live_photo("lroom", 86.0, T + 1, 880, 495, 82)),
        Spr(ink_path([(0, 90), (150, 30), (320, 10), (470, 40)], RED, 10, head=True), 760, 880, w("walks") - 0.1, "wipe", rot=-4),
        Spr(hand("exit line", 46, RED), 860, 960, w("walks") + 0.2, "wipe", rot=-4),
        Spr(P.stopwatch(110), 290, 1120, w("waits") - 0.1, "pop"),
        Spr(photo(img(str(SCR / "room_end.jpg")), 440, 264, 83), 810, 1180, w("looks") - 0.2, "drop", rot=5),
        Spr(stamp("SEEN AGAIN\n= STILL HERE", GREEN, 60, 84), 610, 1440, w("Seen"), "stamp", rot=-6),
    ]
    return Scene("exit", base, els, T, (1.0, 1.08), (594, 980), (594, 1040))


def s_verdict(T: float) -> Scene:
    w = at("verdict")
    base = board(19, [(P.newspaper(560, 700, 91, "THE FINAL\nCOUNT"), 300, 1760, -5)])
    els = [
        Spr(P.folder(1040, 1300, 92, "FINAL CHECK"), 594, 1000, 0.0, "none"),
        file_tag(7, "THE VERDICT"),
        Spr(photo(still("lroom", 300), 540, 304, 93), 594, 600, 0.15, "drop", rot=-3),
        Spr(tag("ONE FINAL COUNT", 94, 28), 594, 800, w("count"), "fade", rot=2),
        Spr(text_card(["GONE,", "WITH PROOF?"], 430, 95, TYPE(44)), 330, 1050, w("Gone") - 0.2, "drop", rot=-3),
        Spr(stamp("ABSENT", RED, 84, 96), 330, 1200, w("Absent"), "stamp", rot=-10),
        Spr(text_card(["WITHOUT", "PROOF?"], 400, 97, TYPE(44)), 860, 1050, w("Without") - 0.2, "drop", rot=3),
        Spr(stamp("PROFESSOR\nDECIDES", BLUE, 56, 98), 860, 1215, w("decides"), "stamp", rot=7),
        Spr(hand("Never a guess.", 84, RED), 600, 1430, w("Never") - 0.1, "wipe", rot=-3),
    ]
    return Scene("verdict", base, els, T, (1.0, 1.07), (594, 1000), (594, 1040))


def s_result(T: float) -> Scene:
    w = at("result")
    base = board(20, [(P.graph_paper(700, 800, 101), 950, 1700, 7)])
    rep, ys = P.report(900, 102)
    c = (594, 690)
    h = len(ys) * 92 + 310
    t_a, t_b = w("Eight", 0), w("decisions")
    els: list = [Spr(rep, *c, 0.05, "drop", rot=-1), file_tag(8, "THE TEST")]
    for i, (_, st, _) in enumerate(P.RESULT):
        t = t_a + (t_b - t_a) * i / (len(ys) - 1)
        col = GREEN if st == "PRESENT" else RED
        els.append(Spr(stamp(st, col, 36, 110 + i), c[0] + 310, c[1] + ys[i] - h / 2 + 2, t, "stamp", rot=-6 + (i % 3) * 4))
    els += [
        Spr(stamp("8 / 8 CORRECT", RED, 104, 120), 600, 1230, w("correct") - 0.1, "stamp", rot=-8),
        Spr(hand("no roll call  ·  no proxies", 54, BLUE), 594, 1335, w("roll") - 0.1, "wipe", rot=-2),
        Spr(P.title_card(860, 121), 594, 1700, w("AttendIQ") - 0.4, "slide_u", rot=-1.5),
    ]
    return Scene("result", base, els, T, (1.0, 1.1), (594, 1000), (594, 1480))


BUILD = {"hook": s_hook, "question": s_question, "phones": s_phones, "door": s_door, "room": s_room,
         "cloud": s_cloud, "verify": s_verify, "exit": s_exit, "verdict": s_verdict, "result": s_result}
_unused = (math,)
