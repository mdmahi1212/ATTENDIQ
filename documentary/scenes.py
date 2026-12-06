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
    return Spr(tag(f"FILE {n:02d}  ·  {name}", 900 + n, 30), 340, 130, 0.15, "slide_l", rot=-2)


# ---------------------------------------------------------------- scenes (16:9 board 2112 x 1188)

def s_hook(T: float) -> Scene:
    w = at("hook")
    base = board(11, [(P.newspaper(680, 860, 1, "THE DAILY\nROLL CALL", "Names, hands, ticks and guesses"), 300, 420, -7),
                      (P.graph_paper(620, 700, 2), 1880, 980, 9), (P.newspaper(560, 700, 3, "WHO SIGNED\nFOR WHOM?"), 1880, 200, 5)])
    els = [
        Spr(P.ledger(760, 4), 830, 560, 0.1, "drop", rot=-3, s=0.86),
        Spr(photo(img(str(SCR / "room_end.jpg")), 440, 290, 5, mode="bw"), 1450, 280, w("ritual") - 0.3, "drop", rot=7),
        Spr(stamp("ROLL CALL", RED, 64, 6), 1450, 480, w("roll"), "stamp", rot=-11),
        Spr(hand("here!", 64, BLUE), 1280, 620, w("Hands"), "wipe", rot=-8),
        Spr(hand("present, sir!", 54, BLUE), 1330, 730, w("raised"), "wipe", rot=-4),
        Spr(circle_scribble(300, 82, seed=1), 645, 822, w("friend"), "wipe", rot=-3),
        Spr(photo(P.silhouette(300, 360, 7), 250, 300, 7, mode="bw"), 1780, 600, w("answers"), "drop", rot=6),
        Str([(790, 815), (1700, 640)], w("answers") + 0.25, 0.8),
        Spr(stamp("PROXY?", RED, 96, 8), 1650, 880, w("never"), "stamp", rot=-10),
    ]
    return Scene("hook", base, els, T, (1.0, 1.08), (1056, 594), (1000, 600))


def s_question(T: float) -> Scene:
    w = at("question")
    base = board(12, [(P.graph_paper(1300, 1000, 21), 1056, 594, 2), (P.newspaper(520, 640, 22, "CLASS\nTIME LOST"), 1850, 880, -6)])
    card = text_card(["WHAT IF A CLASSROOM", "COULD TAKE ATTENDANCE", "BY ITSELF?"], 1100, 23, TYPE(66), align="center", lh=1.3)
    els = [
        Spr(card, 1000, 470, 0.1, "drop", rot=-1.5),
        Str([(1000, 290), (1000, 290)], 0.5, 0.1),
        Spr(ink_path([(0, 0), (160, 8), (330, 2), (460, 10)], RED, 9), 1000, 640, w("itself"), "wipe", rot=-1),
        Spr(stamp("...AND PROVE IT.", RED, 92, 24), 1300, 820, w("prove"), "stamp", rot=-7),
    ]
    return Scene("question", base, els, T, (1.0, 1.1), (1056, 594), (1040, 560))


def s_phones(T: float) -> Scene:
    w = at("phones")
    base = board(13, [(P.newspaper(560, 700, 31, "TWO PHONES,\nONE LAPTOP"), 1940, 300, 5)])
    fw, fh = 1500, 1020
    fp, pts = P.floorplan(fw, fh, 32)
    c = (1000, 580)

    def tb(p: tuple[float, float]) -> tuple[float, float]:
        return c[0] + p[0] - fw / 2, c[1] + p[1] - fh / 2
    door, front, lap = tb(pts["door"]), tb(pts["front"]), tb(pts["laptop"])
    p1 = (door[0] + 130, door[1] - 40)
    p2 = (front[0] + 60, front[1] + 150)
    lp = (lap[0] - 150, lap[1] - 60)
    els = [
        Spr(fp, *c, 0.0, "none"),
        file_tag(1, "THE SETUP"),
        Spr(P.phone(140, still("lgate", 1)), *p1, w("One", 0), "drop", rot=-6),
        Spr(tag("PHONE 1 · DOOR CAMERA", 301, 26), p1[0] + 250, p1[1] - 110, w("door"), "fade", rot=-3),
        Spr(P.phone(140, still("room", 40)), *p2, w("One", 1), "drop", rot=5),
        Spr(tag("PHONE 2 · ROOM CAMERA", 302, 26), p2[0] + 270, p2[1] - 40, w("room"), "fade", rot=2),
        Spr(P.laptop(330, still("lroom", 32)), *lp, w("laptop"), "drop", rot=-3),
        Str([(p1[0] + 40, p1[1]), (lp[0] - 80, lp[1])], w("between") - 0.2, 0.7),
        Str([(p2[0], p2[1] + 60), (lp[0], lp[1] - 70)], w("between"), 0.7),
        Spr(tag("EDGE LAPTOP · GPU AI", 303, 26), lp[0] + 20, lp[1] - 170, w("running"), "fade", rot=-2),
        Glow(lp[0], lp[1], 260, w("AI") - 0.2),
    ]
    return Scene("phones", base, els, T, (1.0, 1.06), (1056, 594), (1080, 620))


def s_door(T: float) -> Scene:
    w = at("door")
    base = board(14, [(P.newspaper(600, 760, 41, "WHO WALKED\nIN TODAY?"), 2020, 1120, 6), (P.graph_paper(560, 600, 42), 200, 1000, -5)])
    face = face_crop()
    chk = text_card(["REAL FACE, NOT A PHOTO", "WHICH STUDENT?", "TWO MODELS AGREE"], 600, 43, TYPE(32))
    cx, cy = 1680, 330
    idp = (1180, 330)
    els = [
        file_tag(2, "THE DOOR"),
        Spr(None, 600, 450, 0.1, "drop", rot=-2, live=live_photo("lgate", 118.0, T + 1, 860, 484, 44)),
        Spr(photo(face, 210, 252, 45, mode="bw"), *idp, w("Which") - 0.3, "drop", rot=-6),
        Spr(chk, cx, cy, w("Real") - 0.2, "drop", rot=2),
        Spr(checkmark(44), cx + 250, cy - 44, w("photo"), "wipe", dur=0.3),
        Spr(checkmark(44), cx + 250, cy - 2, w("student"), "wipe", dur=0.3),
        Spr(checkmark(44), cx + 250, cy + 40, w("agree"), "wipe", dur=0.3),
        Spr(tag("buffalo_l", 46, 28), 1110, 620, w("Two") - 0.1, "fade", rot=-4),
        Spr(tag("glintr100", 47, 28), 1360, 650, w("models"), "fade", rot=3),
        Str([(1110, 600), (1160, 440)], w("models") + 0.1, 0.5),
        Str([(1360, 630), (1210, 440)], w("agree") - 0.2, 0.5),
        Spr(stamp("PRESENT", GREEN, 86, 48), 1500, 800, w("present"), "stamp", rot=-8),
        Spr(stamp("LATE", ORANGE, 86, 49), 1830, 820, w("late"), "stamp", rot=7),
    ]
    return Scene("door", base, els, T, (1.0, 1.07), (1056, 594), (1000, 560))


def s_room(T: float) -> Scene:
    w = at("room")
    base = board(15, [(P.graph_paper(1000, 600, 51), 1500, 1000, -3)])
    fr = [still("room", t) for t in (40, 45, 50, 55)]
    els = [
        file_tag(3, "THE ROOM"),
        Spr(None, 580, 440, 0.05, "drop", rot=2, live=live_photo("lroom", 32.0, T + 1, 880, 495, 52)),
        Spr(P.film_strip(fr, ["+0 s", "+5 s", "+10 s", "+15 s"], 200), 1530, 230, w("every") - 0.3, "slide_r", rot=-2),
        Spr(photo(img(str(SCR / "room_timeline.jpg"))[:672], 720, 324, 54, tapes=2), 1500, 600, w("timeline") - 0.2, "drop", rot=3),
        Spr(stamp("EVERY 5 SECONDS", RED, 64, 53), 640, 820, w("seconds"), "stamp", rot=-6),
        Spr(hand("who is really there?", 54, BLUE), 1520, 880, w("really") - 0.2, "wipe", rot=-4),
    ]
    return Scene("room", base, els, T, (1.0, 1.06), (1056, 594), (1080, 560))


def s_cloud(T: float) -> Scene:
    w = at("cloud")
    base = board(16, [(P.newspaper(600, 760, 61, "PRIVACY\nBY DESIGN", "Faces stay in the room"), 220, 1000, -6),
                      (P.graph_paper(560, 640, 62), 1900, 1000, 6)])
    a, b = (640, 470), (1440, 330)

    def path(k: int):
        def f(tt: float) -> tuple[float, float]:
            u = (tt / 1.6) % 1.0
            u = u * u * (3 - 2 * u)
            L = math.hypot(b[0] - a[0], b[1] - a[1])
            return a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u + 4 * 0.05 * L * u * (1 - u)
        return f
    t_env = w("events")
    els = [
        file_tag(4, "THE CLOUD"),
        Spr(photo(img(str(SCR / "room_end.jpg")), 500, 300, 63), 420, 480, 0.1, "drop", rot=-4),
        Spr(tag("CLASSROOM  +  EDGE LAPTOP", 64, 26), 420, 690, 0.4, "fade", rot=-2),
        Spr(P.cloud_note(480, 66), 1650, 330, 0.3, "drop", rot=4),
        Spr(stamp("NO VIDEO\nLEAVES THE ROOM", RED, 58, 65), 760, 820, w("leaves"), "stamp", rot=-8),
        Str([a, b], w("travel") - 0.3, 0.8, sag=0.05),
        Spr(tag("MQTT", 67, 34), 1040, 300, w("MQTT"), "stamp", rot=6),
        Spr(text_card(["RULE ENGINE", "thinks every minute"], 440, 68, TYPE(30)), 1600, 760, w("rule") - 0.1, "drop", rot=3),
        Spr(P.gear(80), 1290, 740, w("rule") - 0.3, "pop", spin=-40),
        *[Spr(P.envelope(96), 0, 0, t_env + k * 0.55, "fade", dur=0.2, path=path(k)) for k in range(3)],
        Glow(1650, 310, 300, w("cloud")),
    ]
    return Scene("cloud", base, els, T, (1.0, 1.06), (1056, 594), (1100, 560))


def s_verify(T: float) -> Scene:
    w = at("verify")
    base = board(17, [(P.newspaper(620, 780, 71, "VERIFY\nNOW", "A push to every unmarked student"), 2000, 1110, 6),
                      (P.graph_paper(560, 700, 72), 220, 980, -4)])
    face = face_crop()
    scr = [P.app_screen(560, 1150, k, face) for k in range(3)]
    ph = [P.phone(380, s) for s in scr]
    t1, t2 = w("liveness"), w("code")
    els = [
        file_tag(5, "PROOF ON THE PHONE"),
        Spr(hand("count ≠ marked", 58, RED), 1600, 160, w("numbers") - 0.2, "wipe", rot=-5),
        Spr(stamp("FACE", RED, 64, 73), 640, 330, w("face"), "stamp", rot=-9),
        Spr(stamp("LIVENESS", RED, 58, 74), 1500, 440, t1, "stamp", rot=8),
        Spr(stamp("ROOM CODE", RED, 58, 75), 620, 640, t2, "stamp", rot=-6),
        Spr(stamp("VERIFIED", GREEN, 104, 76), 1520, 780, T - 1.25, "stamp", rot=-6),
        Spr(None, 1056, 540, 0.1, "drop", rot=-2, live=lambda tt: ph[0] if tt + 0.1 < t1 else ph[1] if tt + 0.1 < t2 else ph[2]),
    ]
    return Scene("verify", base, els, T, (1.0, 1.06), (1056, 594), (1056, 560))


def s_exit(T: float) -> Scene:
    w = at("exit")
    base = board(18, [(P.graph_paper(1000, 640, 81), 1500, 1000, 3)])
    els = [
        file_tag(6, "LEAVING"),
        Spr(None, 600, 450, 0.05, "drop", rot=-2, live=live_photo("lroom", 86.0, T + 1, 880, 495, 82)),
        Spr(ink_path([(0, 90), (150, 30), (320, 10), (470, 40)], RED, 10, head=True), 1300, 330, w("walks") - 0.1, "wipe", rot=-4),
        Spr(hand("exit line", 46, RED), 1350, 430, w("walks") + 0.2, "wipe", rot=-4),
        Spr(P.stopwatch(110), 1220, 720, w("waits") - 0.1, "pop"),
        Spr(photo(img(str(SCR / "room_end.jpg")), 440, 264, 83), 1760, 400, w("looks") - 0.2, "drop", rot=5),
        Spr(stamp("SEEN AGAIN\n= STILL HERE", GREEN, 60, 84), 1700, 760, w("Seen"), "stamp", rot=-6),
    ]
    return Scene("exit", base, els, T, (1.0, 1.08), (1056, 594), (1080, 560))


def s_verdict(T: float) -> Scene:
    w = at("verdict")
    base = board(19, [(P.newspaper(560, 700, 91, "THE FINAL\nCOUNT"), 1980, 1000, -5)])
    els = [
        Spr(P.folder(1840, 1020, 92, "FINAL CHECK"), 1056, 610, 0.0, "none"),
        file_tag(7, "THE VERDICT"),
        Spr(photo(still("lroom", 300), 560, 315, 93), 560, 430, 0.15, "drop", rot=-3),
        Spr(tag("ONE FINAL COUNT", 94, 28), 560, 640, w("count"), "fade", rot=2),
        Spr(text_card(["GONE,", "WITH PROOF?"], 430, 95, TYPE(44)), 1160, 340, w("Gone") - 0.2, "drop", rot=-3),
        Spr(stamp("ABSENT", RED, 84, 96), 1160, 500, w("Absent"), "stamp", rot=-10),
        Spr(text_card(["WITHOUT", "PROOF?"], 400, 97, TYPE(44)), 1660, 340, w("Without") - 0.2, "drop", rot=3),
        Spr(stamp("PROFESSOR\nDECIDES", BLUE, 56, 98), 1660, 515, w("decides"), "stamp", rot=7),
        Spr(hand("Never a guess.", 84, RED), 1400, 760, w("Never") - 0.1, "wipe", rot=-3),
    ]
    return Scene("verdict", base, els, T, (1.0, 1.07), (1056, 594), (1080, 560))


def s_result(T: float) -> Scene:
    w = at("result")
    base = board(20, [(P.graph_paper(700, 800, 101), 1950, 950, 7)])
    rep, ys = P.report(900, 102)
    c, k = (560, 590), 0.86
    h = len(ys) * 92 + 310
    t_a, t_b = w("Eight", 0), w("decisions")
    els: list = [Spr(rep, *c, 0.05, "drop", rot=-1, s=k), file_tag(8, "THE TEST")]
    for i, (_, st, _) in enumerate(P.RESULT):
        t = t_a + (t_b - t_a) * i / (len(ys) - 1)
        col = GREEN if st == "PRESENT" else RED
        els.append(Spr(stamp(st, col, 36, 110 + i), c[0] + 310 * k, c[1] + (ys[i] - h / 2 + 2) * k, t, "stamp",
                       rot=-6 + (i % 3) * 4, s=k))
    els += [
        Spr(stamp("8 / 8 CORRECT", RED, 104, 120), 1450, 260, w("correct") - 0.1, "stamp", rot=-8),
        Spr(hand("no roll call  ·  no proxies", 54, BLUE), 1450, 420, w("roll") - 0.1, "wipe", rot=-2),
        Spr(P.title_card(800, 121), 1450, 760, w("AttendIQ") - 0.4, "slide_u", rot=-1.5),
    ]
    return Scene("result", base, els, T, (1.0, 1.1), (1056, 594), (1250, 640))


def layer_card(n: int, name: str, lines: list[str], seed: int, w: int = 400) -> np.ndarray:
    from collage import HEAD
    return text_card(lines, w, seed, TYPE(24), pad=22, lh=1.35, head=(f"{n}  {name}", HEAD(30)))


def s_architecture(T: float) -> Scene:
    w = at("architecture")
    base = board(21, [(P.graph_paper(1900, 1000, 211), 1056, 600, 1)])
    L = [("DEVICES", ["door + room phone cameras", "student phones, ESP32 LED"], "sense"),
         ("CONNECTIVITY", ["Wi-Fi, MQTT (Mosquitto)", "ingest -> HTTPS"], "connect"),
         ("EDGE COMPUTING", ["laptop GPU: YOLO11x,", "InsightFace, tracking"], "AI"),
         ("DATA STORAGE", ["Supabase Postgres:", "events + attendance"], "stores"),
         ("DATA ABSTRACTION", ["SQL rule engine,", "runs every minute"], "decisions"),
         ("APPLICATION", ["Next.js web portals:", "student, professor, admin"], "portals"),
         ("COLLABORATION", ["push alerts, appeals,", "reports, AI review"], "review")]
    pos = [(330, 360), (800, 360), (1270, 360), (1740, 360), (1740, 760), (1270, 760), (800, 760)]
    ts = [w(k) - 0.5 for _, _, k in L]
    els: list = [file_tag(9, "ARCHITECTURE"),
                 Spr(stamp("CISCO 7-LAYER IoT MODEL", RED, 52, 212), 1150, 120, w("seven") - 0.1, "stamp", rot=-3)]
    for i, ((name, lines, _), (x, y)) in enumerate(zip(L, pos)):
        els.append(Spr(layer_card(i + 1, name, lines, 220 + i), x, y, ts[i], "drop", rot=(-2, 1.5, -1, 2, -1.5, 1, -2)[i]))
        if i:
            els.append(Str([(pos[i - 1][0], pos[i - 1][1] - 100), (x, y - 100)], ts[i] + 0.1, 0.5, sag=0.03))
    route = [(x, y - 100) for x, y in pos]
    seg = [math.hypot(b[0] - a[0], b[1] - a[1]) for a, b in zip(route, route[1:])]
    tot = sum(seg)

    def along(tt: float) -> tuple[float, float]:
        d = (tt * 520) % tot
        for (a, b), sl in zip(zip(route, route[1:]), seg):
            if d <= sl:
                f = d / sl
                return a[0] + (b[0] - a[0]) * f, a[1] + (b[1] - a[1]) * f + 4 * 0.03 * sl * f * (1 - f)
            d -= sl
        return route[-1]
    els += [Spr(P.envelope(84), 0, 0, ts[-1] + 0.6 + k * 1.1, "fade", dur=0.2, path=along) for k in range(3)]
    return Scene("architecture", base, els, T, (1.0, 1.05), (1056, 594), (1056, 570))


def s_pipeline(T: float) -> Scene:
    w = at("pipeline")
    base = board(22, [(P.newspaper(560, 700, 221, "ONE CLASS,\nSTART TO\nFINISH"), 2090, 1140, 6)])
    stops = [("START", ["door camera marks", "present or late"], ("start", 1)),
             ("EVERY 5 s", ["room camera looks", "again: who is here"], ("five", 0)),
             ("COUNT > MARKED", ["push: verify on phone", "face, blink, QR"], ("verify", 0)),
             ("SOMEONE LEAVES", ["exit line, wait,", "look again"], ("leaves", 0)),
             ("END - 5 min", ["one final count,", "professor alerted"], ("minutes", 0)),
             ("FINALIZE", ["rule engine decides,", "report is ready"], ("finalizes", 0))]
    xs = [250 + i * 322 for i in range(6)]
    ry = 580
    ts = [w(k, n) - 0.4 for _, _, (k, n) in stops]
    els: list = [file_tag(10, "PIPELINE"),
                 Spr(stamp("ONE CLASS  ·  START TO FINISH", RED, 50, 222), 1150, 120, 0.2, "stamp", rot=-3),
                 Spr(ink_path([(0, 0), (500, 6), (1000, -4), (1500, 5), (1700, 0)], (40, 36, 32), 8, head=True),
                     1090, ry, 0.3, "wipe", dur=1.2)]
    from collage import HEAD
    for i, ((name, lines, _), x) in enumerate(zip(stops, xs)):
        up = i % 2 == 0
        y = ry - 215 if up else ry + 215
        card = text_card(lines, 316, 230 + i, TYPE(23), pad=18, lh=1.35, head=(name, HEAD(29)))
        els.append(Spr(card, x, y, ts[i], "drop", rot=(-2, 2, -1, 1.5, -2, 1)[i]))
        els.append(Str([(x, ry), (x, y + (70 if up else -70))], ts[i] + 0.15, 0.35, sag=0.0))

    def marker(tt: float) -> tuple[float, float]:
        t = tt + ts[0] - 0.3
        x = xs[0]
        for i in range(1, len(xs)):
            if t >= ts[i]:
                x = xs[i]
            elif t > ts[i] - 0.7:
                f = (t - (ts[i] - 0.7)) / 0.7
                x = xs[i - 1] + (xs[i] - xs[i - 1]) * f * f * (3 - 2 * f)
        return x, ry - 4
    els.append(Spr(P.stopwatch(34), 0, 0, ts[0] - 0.3, "fade", dur=0.3, path=marker))
    return Scene("pipeline", base, els, T, (1.0, 1.05), (1056, 594), (1056, 600))


BUILD = {"hook": s_hook, "question": s_question, "phones": s_phones, "architecture": s_architecture, "pipeline": s_pipeline, "door": s_door, "room": s_room,
         "cloud": s_cloud, "verify": s_verify, "exit": s_exit, "verdict": s_verdict, "result": s_result}
