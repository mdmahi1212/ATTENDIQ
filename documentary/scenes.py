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
SHORT = __import__("os").environ.get("DOC_CUT") == "short"
VOICE = D / ("voice_short" if SHORT else "voice")  # the 1:30 cut is read by the two team voices
LEAD, TAIL = (0.25, 0.6) if SHORT else (0.45, 0.6)  # short cut: shorter lead-in (2026-12-12)
SCR = D / "assets"
VID = {"door": str(D.parent / "demo/videos/door.mp4"), "room": str(D.parent / "demo/videos/room.MOV"),
       "lgate": str(SCR / "live_gate.mp4"), "lroom": str(SCR / "live_inside.mp4")}
ORANGE = (196, 84, 18)


def words(sid: str, voice: Path | None = None) -> list[dict]:
    return json.loads(((voice or VOICE) / f"{sid}.json").read_text(encoding="utf-8"))


def voice_len(sid: str) -> float:
    w = words(sid)
    return w[-1]["t"] + w[-1]["d"]


def at(sid: str):
    ws = words(sid)

    def find(wl: list[dict], word: str, n: int) -> float | None:
        hits = [w["t"] for w in wl if w["w"].lower().strip(".,?!:’'") == word.lower()]
        return hits[n] if len(hits) > n else None

    def f(word: str, n: int = 0) -> float:
        t = find(ws, word, n)
        if t is None and SHORT:
            # The short script dropped this word: keep the animation at the same point of the scene as in the long cut.
            long = words(sid, D / "voice")
            lt = find(long, word, n)
            if lt is not None:
                t = lt / (long[-1]["t"] + long[-1]["d"]) * (ws[-1]["t"] + ws[-1]["d"])
        if t is None:
            raise KeyError(f"{sid}: '{word}' #{n}")
        return t + LEAD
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
    base = board(11, [(P.newspaper(680, 860, 1, "ATTENDANCE\nGOES MOBILE", "Bluetooth beacons and GPS check-ins"), 300, 420, -7),
                      (P.graph_paper(620, 700, 2), 1900, 1000, 9), (P.newspaper(560, 700, 3, "PROXY BY\nPHONE?"), 1900, 210, 5)])
    ph = (1020, 520)
    els = [
        Spr(P.ledger(760, 4), 430, 640, 0.1, "drop", rot=-6, s=0.55),
        Spr(stamp("OUT OF DATE", RED, 60, 5), 430, 650, w("names"), "stamp", rot=-14),
        Spr(P.phone(300, P.checkin_screen(560, 1150)), *ph, w("app") - 0.2, "drop", rot=-3),
        Spr(tag("BLUETOOTH: OK", 6, 30), 1420, 360, w("Bluetooth"), "fade", rot=-2),
        Str([(ph[0] + 130, 360), (1290, 360)], w("Bluetooth"), 0.4, sag=0.0),
        Spr(tag("LOCATION: OK", 9, 30), 1420, 500, w("location", 0), "fade", rot=2),
        Str([(ph[0] + 130, 500), (1300, 500)], w("location", 0), 0.4, sag=0.0),
        Spr(stamp("A PHONE IS\nNOT A PERSON", RED, 62, 10), ph[0], 860, w("person"), "stamp", rot=-6),
        Spr(photo(P.silhouette(300, 360, 7), 250, 300, 7, mode="bw"), 1790, 560, w("friend"), "drop", rot=6),
        Str([(ph[0] + 140, 640), (1720, 560)], w("carry") - 0.1, 0.7),
        Spr(hand("a friend has it", 46, BLUE), 1790, 790, w("carry") + 0.3, "wipe", rot=-4),
        Spr(stamp("FAKED", RED, 56, 8), 1470, 530, w("faked"), "stamp", rot=10),
    ]
    return Scene("hook", base, els, T, (1.0, 1.07), (1056, 594), (1056, 560))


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
    base = board(13, [(P.graph_paper(600, 700, 31), 2000, 1050, 5)])
    fw, fh = 1400, 1000
    fp, pts = P.floorplan(fw, fh, 32)
    c = (900, 590)

    def tb(p: tuple[float, float]) -> tuple[float, float]:
        return c[0] + p[0] - fw / 2, c[1] + p[1] - fh / 2
    door, front, lap = tb(pts["door"]), tb(pts["front"]), tb(pts["laptop"])
    # The door is in the front corner. Camera 1: inside, along the front wall, aimed straight at the doorway (faces of
    # people walking in). Camera 2: at the front, looking over the seats. (User corrections 2026-12-12.)
    c1, a1 = (door[0] + 230, door[1]), 0   # the cctv sprite's lens points left: at the door
    c2, a2 = (front[0], front[1] + 40), 90  # +90 deg turns the lens down into the room
    lp = (1790, 900)  # the edge laptop sits outside the plan, so it never covers a camera's view

    def lens(cxy: tuple[float, float], rot: float) -> tuple[float, float]:
        dx, dy = -0.4 * 230, -0.18 * 230 * 0.75  # lens offset from the sprite centre before rotation
        r = math.radians(rot)
        return cxy[0] + dx * math.cos(r) + dy * math.sin(r), cxy[1] - dx * math.sin(r) + dy * math.cos(r)
    l1, l2 = lens(c1, a1), lens(c2, a2)
    els = [
        Spr(fp, *c, 0.0, "none"),
        file_tag(1, "THE SETUP"),
        Spr(stamp("HIGH-RES  ·  OPTICAL ZOOM", RED, 48, 304), 1100, 105, w("optical") - 0.1, "stamp", rot=-3),
        Spr(P.fov(190, 50), *l1, w("door") + 0.1, "fade", rot=180 + a1, dur=0.6),
        Spr(P.cctv(230), *c1, w("door") - 0.2, "drop", rot=a1),
        Spr(tag("CAMERA 1 · FACING THE DOOR", 301, 26), c1[0] - 60, c1[1] + 330, w("door"), "fade", rot=-2),
        Spr(P.fov(640, 72, (60, 110, 200)), *l2, w("room") + 0.1, "fade", rot=180 + a2, dur=0.6),
        Spr(P.cctv(230), *c2, w("room") - 0.2, "drop", rot=a2),
        Spr(tag("CAMERA 2 · FRONT, FACING THE ROOM", 302, 26), c2[0] + 300, c2[1] - 30, w("room"), "fade", rot=2),
        Spr(P.phone(130, still("lgate", 1)), 1800, 470, w("phones") - 0.3, "drop", rot=-8),
        Spr(P.phone(130, still("room", 40)), 1950, 500, w("phones") - 0.1, "drop", rot=7),
        Spr(tag("OUR TEST RIG: 2 PHONES", 305, 26), 1880, 680, w("played"), "fade", rot=-3),
        Spr(P.laptop(330, still("lroom", 32)), *lp, w("laptop"), "drop", rot=-3),
        Str([(c1[0] + 70, c1[1] + 10), (lp[0] - 150, lp[1] + 20)], w("between") - 0.2, 0.7),
        Str([(c2[0] + 40, c2[1] - 40), (lp[0] - 60, lp[1] - 90)], w("between"), 0.7, sag=0.12),
        Spr(tag("EDGE LAPTOP · GPU AI", 303, 26), lp[0] + 10, lp[1] + 150, w("runs"), "fade", rot=-2),
        Glow(lp[0], lp[1], 260, w("AI") - 0.2),
    ]
    return Scene("phones", base, els, T, (1.0, 1.06), (1056, 594), (1080, 620))


def s_door(T: float) -> Scene:
    w = at("door")
    base = board(14, [(P.newspaper(600, 760, 41, "WHO WALKED\nIN TODAY?"), 2080, 1160, 6), (P.graph_paper(560, 600, 42), 200, 1000, -5)])
    face = face_crop()
    chk = text_card(["REAL FACE, NOT A PHOTO", "WHICH STUDENT?", "TWO MODELS AGREE"], 600, 43, TYPE(32))
    cx, cy = 1680, 300
    idp = (1180, 330)
    lights = [P.door_light(140, None), P.door_light(140, (40, 220, 90)), P.door_light(140, (235, 50, 40))]
    tg, tr = w("green"), w("red")
    els = [
        file_tag(3, "THE DOOR"),
        Spr(photo(face, 210, 252, 45, mode="bw"), *idp, w("Which") - 0.3, "drop", rot=-6),
        Spr(chk, cx, cy, w("Real") - 0.2, "drop", rot=2),
        Spr(checkmark(44), cx + 250, cy - 44, w("photo"), "wipe", dur=0.3),
        Spr(checkmark(44), cx + 250, cy - 2, w("student"), "wipe", dur=0.3),
        Spr(checkmark(44), cx + 250, cy + 40, w("agree"), "wipe", dur=0.3),
        Spr(tag("buffalo_l", 46, 28), 1110, 620, w("Two") - 0.1, "fade", rot=-4),
        Spr(tag("glintr100", 47, 28), 1360, 650, w("models"), "fade", rot=3),
        Str([(1110, 600), (1160, 440)], w("models") + 0.1, 0.5),
        Str([(1360, 630), (1210, 440)], w("agree") - 0.2, 0.5),
        Spr(stamp("PRESENT", GREEN, 80, 48), 1240, 830, w("present"), "stamp", rot=-8),
        Spr(stamp("LATE", ORANGE, 80, 49), 1560, 850, w("late"), "stamp", rot=7),
        Spr(tag("DOOR LIGHT", 50, 26), 1860, 780, w("light"), "fade", rot=3),
        Spr(None, 600, 450, 0.1, "drop", rot=-2, live=live_photo("lgate", 118.0, T + 1, 860, 484, 44)),
        Spr(None, 1860, 600, w("light") - 0.2, "drop", rot=3,
            live=lambda tt: lights[2] if tt + w("light") - 0.2 >= tr else lights[1] if tt + w("light") - 0.2 >= tg else lights[0]),
    ]
    return Scene("door", base, els, T, (1.0, 1.07), (1056, 594), (1056, 560))


def s_room(T: float) -> Scene:
    w = at("room")
    base = board(15, [(P.graph_paper(1000, 600, 51), 1500, 1050, -3)])
    fr = [still("room", t) for t in (40, 45, 50, 55)]
    els = [
        file_tag(5, "THE ROOM"),
        Spr(P.film_strip(fr, ["+0 s", "+5 s", "+10 s", "+15 s"], 200), 1530, 230, w("every") - 0.3, "slide_r", rot=-2),
        Spr(photo(img(str(SCR / "room_timeline.jpg"))[:672], 640, 288, 54, tapes=2), 1400, 560, w("timeline") - 0.2, "drop", rot=3),
        Spr(stamp("EVERY 5 SECONDS", RED, 56, 53), 600, 820, w("seconds"), "stamp", rot=-6),
        Spr(stamp("MISSED AT THE DOOR?\nMARKED BY THE ROOM", GREEN, 40, 55), 1100, 850, w("marks") - 0.1, "stamp", rot=4),
        Spr(photo(P.silhouette(300, 360, 56), 200, 240, 56, mode="bw"), 1880, 560, w("stranger") - 0.2, "drop", rot=6),
        Spr(tag("UNKNOWN FACE", 57, 26), 1880, 740, w("seat"), "fade", rot=-3),
        Spr(stamp("PROFESSOR\nALERTED", RED, 50, 58), 1640, 860, w("alerted") - 0.1, "stamp", rot=-6),
        Spr(None, 580, 440, 0.05, "drop", rot=2, live=live_photo("lroom", 32.0, T + 1, 880, 495, 52)),
    ]
    return Scene("room", base, els, T, (1.0, 1.06), (1056, 594), (1080, 560))


def s_cloud(T: float) -> Scene:
    w = at("cloud")
    base = board(16, [(P.newspaper(600, 760, 61, "PRIVACY\nBY DESIGN", "Faces stay in the room"), 220, 1050, -6),
                      (P.graph_paper(560, 640, 62), 1900, 1050, 6)])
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
        file_tag(6, "THE CLOUD"),
        Spr(photo(img(str(SCR / "room_end.jpg")), 500, 300, 63), 420, 480, 0.1, "drop", rot=-4),
        Spr(tag("CLASSROOM  +  EDGE LAPTOP", 64, 26), 420, 690, 0.4, "fade", rot=-2),
        Spr(P.cloud_note(480, 66), 1650, 330, 0.3, "drop", rot=4),
        Spr(stamp("NO VIDEO\nLEAVES THE ROOM", RED, 54, 65), 460, 860, w("leaves"), "stamp", rot=-8),
        Str([a, b], w("travel") - 0.3, 0.8, sag=0.05),
        Spr(tag("MQTT", 67, 34), 1040, 300, w("MQTT"), "stamp", rot=6),
        Spr(text_card(["WI-FI DOWN?", "events wait in the", "laptop's outbox"], 380, 69, TYPE(28)), 960, 640, w("drops") - 0.1, "drop", rot=-2),
        Spr(stamp("SENT LATER", BLUE, 44, 70), 990, 820, w("later") - 0.1, "stamp", rot=6),
        Spr(text_card(["RULE ENGINE", "thinks every minute"], 440, 68, TYPE(30)), 1650, 760, w("rule") - 0.1, "drop", rot=3),
        Spr(P.gear(80), 1360, 720, w("rule") - 0.3, "pop", spin=-40),
        *[Spr(P.envelope(96), 0, 0, t_env + k * 0.55, "fade", dur=0.2, path=path(k)) for k in range(3)],
        Glow(1650, 310, 300, w("cloud", 1)),
    ]
    return Scene("cloud", base, els, T, (1.0, 1.06), (1056, 594), (1100, 560))


def s_verify(T: float) -> Scene:
    w = at("verify")
    base = board(17, [(P.newspaper(620, 780, 71, "VERIFY\nNOW", "A push to every unmarked student"), 2000, 1110, 6),
                      (P.graph_paper(560, 700, 72), 220, 1000, -4)])
    face = face_crop()
    room = img(str(SCR / "room_end.jpg"))
    scr = [P.app_screen(560, 1150, 0, face), P.app_screen(560, 1150, 1, face), P.seat_screen(560, 1150, room),
           P.app_screen(560, 1150, 3, face)]
    ph = [P.phone(380, s) for s in scr]
    t1, t2, t3 = w("liveness"), w("tap"), w("rotating")
    px, py = P.ROOM_PEOPLE[P.YOU]
    seen = P.overlay_boxes(room, [(px - 0.09, py - 0.2, px + 0.1, py + 0.28, (40, 200, 90), "person in this seat")])
    els = [
        file_tag(7, "PROOF ON THE PHONE"),
        Spr(hand("count ≠ marked", 54, RED), 1000, 960 - 900 + 40, w("numbers") - 0.2, "wipe", rot=-5),
        Spr(tag("OWN REGISTERED PHONE ONLY", 77, 26), 1520, 130, w("registered"), "fade", rot=2),
        Spr(stamp("FACE", RED, 60, 73), 600, 330, w("face"), "stamp", rot=-9),
        Spr(stamp("LIVENESS", RED, 56, 74), 600, 500, t1, "stamp", rot=6),
        Spr(stamp("SEAT", RED, 60, 75), 600, 670, w("seat"), "stamp", rot=-6),
        Spr(photo(seen, 520, 293, 78), 1580, 430, w("camera", 0) - 0.2, "drop", rot=3),
        Str([(1230, 500), (1340, 450)], w("checks"), 0.4, sag=0.0),
        Spr(tag("ROOM CAMERA: SOMEONE IS THERE", 79, 24), 1580, 630, w("sitting"), "fade", rot=-2),
        Spr(tag("BACKUP: ROOM CODE, NEW EVERY 20 s", 80, 24), 1580, 760, w("backup") - 0.4, "fade", rot=2),
        Spr(None, 1056, 540, 0.1, "drop", rot=-2,
            live=lambda tt: ph[3] if tt + 0.1 >= t3 else ph[2] if tt + 0.1 >= t2 else ph[1] if tt + 0.1 >= t1 else ph[0]),
        Spr(stamp("VERIFIED", GREEN, 96, 76), 1056, 560, T - 1.1, "stamp", rot=-8),
    ]
    return Scene("verify", base, els, T, (1.0, 1.06), (1056, 594), (1056, 560))


def s_exit(T: float) -> Scene:
    w = at("exit")
    base = board(18, [(P.graph_paper(1000, 640, 81), 1500, 1050, 3)])
    els = [
        file_tag(8, "LEAVING"),
        Spr(ink_path([(0, 90), (150, 30), (320, 10), (470, 40)], RED, 10, head=True), 1300, 330, w("walks") - 0.1, "wipe", rot=-4),
        Spr(hand("exit line", 46, RED), 1350, 430, w("walks") + 0.2, "wipe", rot=-4),
        Spr(tag("BODY TRACKING: NO FACE NEEDED", 85, 26), 600, 760, w("follows"), "fade", rot=-2),
        Spr(P.stopwatch(110), 1220, 720, w("waits") - 0.1, "pop"),
        Spr(photo(img(str(SCR / "room_end.jpg")), 440, 264, 83), 1760, 400, w("looks") - 0.2, "drop", rot=5),
        Spr(stamp("SEEN AGAIN\n= STILL HERE", GREEN, 60, 84), 1700, 760, w("Seen"), "stamp", rot=-6),
        Spr(None, 600, 450, 0.05, "drop", rot=-2, live=live_photo("lroom", 86.0, T + 1, 880, 495, 82)),
    ]
    return Scene("exit", base, els, T, (1.0, 1.08), (1056, 594), (1080, 560))


def s_verdict(T: float) -> Scene:
    w = at("verdict")
    base = board(19, [(P.newspaper(560, 700, 91, "THE FINAL\nCOUNT"), 1980, 1000, -5)])
    els = [
        Spr(P.folder(1840, 1020, 92, "FINAL CHECK"), 1056, 610, 0.0, "none"),
        file_tag(9, "THE VERDICT"),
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
    els: list = [Spr(rep, *c, 0.05, "drop", rot=-1, s=k), file_tag(13, "THE TEST")]
    for i, (_, st, _) in enumerate(P.RESULT):
        t = t_a + (t_b - t_a) * i / (len(ys) - 1)
        col = GREEN if st == "PRESENT" else RED
        els.append(Spr(stamp(st, col, 36, 110 + i), c[0] + 310 * k, c[1] + (ys[i] - h / 2 + 2) * k, t, "stamp",
                       rot=-6 + (i % 3) * 4, s=k))
    els += [
        Spr(stamp("8 / 8 CORRECT", RED, 104, 120), 1450, 260, w("correct") - 0.1, "stamp", rot=-8),
        Spr(hand("no proxies  ·  no guessing", 54, BLUE), 1450, 420, w("proxies") - 0.1, "wipe", rot=-2),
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
    els: list = [file_tag(2, "ARCHITECTURE"),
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
    if SHORT:
        # The 1:30 cut only names the architecture: its finished picture, still, no build-up (user decision 2026-12-12).
        els = [e for e in els if not (isinstance(e, Spr) and e.path)]
        for e in els:
            e.t0 = 0.0
            if isinstance(e, Spr):
                e.anim, e.dur = "none", 0.0
            else:
                e.dur = 1e-3
        return Scene("architecture", base, els, T, (1.0, 1.0), (1056, 594), (1056, 594))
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
    els: list = [file_tag(12, "PIPELINE"),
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


def s_zoom(T: float) -> Scene:
    w = at("zoom")
    base = board(23, [(P.graph_paper(900, 700, 231), 1700, 1000, 4), (P.newspaper(560, 700, 232, "THE LAST\nROW PROBLEM"), 180, 1050, -6)])
    fr = still("room", 40)
    hx0, hy0, hx1, hy1 = 0.712, 0.445, 0.79, 0.585
    H_, W_ = fr.shape[:2]
    crop = fr[int(hy0 * H_):int(hy1 * H_), int(hx0 * W_):int(hx1 * W_)]
    pw, ph = 960, 540
    pf = PhotoFrame(pw, ph, 233)
    plain = pf.frame(fr)
    tiles = pf.frame(P.grid_lines(fr, 2))
    boxed = pf.frame(P.overlay_boxes(P.grid_lines(fr, 2), [(0.695, 0.43, 0.8, 0.78, (40, 200, 90), "body"),
                                                         (hx0, hy0, hx1, hy1, (255, 200, 0), "")]))
    t_t, t_h = w("tiles"), w("head")
    pc = (600, 440)
    hb = (pc[0] + (hx1 - 0.5) * pw, pc[1] + ((hy0 + hy1) / 2 - 0.5) * ph)
    els = [
        file_tag(4, "THE LAST ROW"),
        Spr(stamp("TINY FACES", RED, 60, 234), 420, 830, w("tiny"), "stamp", rot=-8),
        Spr(tag("2 x 2 TILES", 235, 28), 900, 830, t_t, "fade", rot=3),
        Spr(magnifier_l := P.magnifier(crop, 150, sharp=False), 1330, 400, w("digital") - 0.4, "pop"),
        Spr(tag("PHONE: DIGITAL ZOOM", 236, 26), 1330, 640, w("digital"), "fade", rot=-2),
        Spr(P.magnifier(crop, 150, sharp=True), 1780, 400, w("optical-zoom") - 0.2, "pop"),
        Spr(tag("OPTICAL ZOOM CAMERA", 237, 26), 1780, 640, w("lens"), "fade", rot=2),
        Str([hb, (1220, 330)], w("digital") - 0.2, 0.5),
        Str([(1430, 300), (1680, 300)], w("optical-zoom"), 0.5),
        Spr(stamp("LAST ROW: SHARP", GREEN, 60, 238), 1560, 840, w("sharp") - 0.1, "stamp", rot=-6),
        Spr(None, *pc, 0.1, "drop", rot=-1.5,
            live=lambda tt: boxed if tt + 0.1 >= t_h else tiles if tt + 0.1 >= t_t else plain),
    ]
    _ = magnifier_l
    return Scene("zoom", base, els, T, (1.0, 1.06), (1056, 594), (1080, 560))


def s_cheating(T: float) -> Scene:
    w = at("cheating")
    base = board(24, [(P.graph_paper(1900, 1000, 241), 1056, 600, -1)])
    room = img(str(SCR / "room_end.jpg"))
    empty = P.overlay_boxes(room, [(0.66, 0.55, 0.8, 0.8, (220, 40, 40), "nobody here")])
    items = [
        (photo(face_crop(), 200, 240, 242, mode="bw"), "PHOTO OF A FACE", "anti-spoof check", w("photo"), (380, 330)),
        (P.phone(120, P.checkin_screen(560, 1150)), "FRIEND'S PHONE", "one phone per student", w("friend's"), (1056, 330)),
        (photo(P.qr(240, 9), 200, 200, 243), "SCREENSHOT OF THE CODE", "expires in 20 s", w("screenshot"), (1730, 330)),
        (photo(P.map_pin(300, 220, 244), 270, 200, 244), "FAKE LOCATION", "GPS alone proves nothing", w("fake"), (700, 740)),
        (photo(empty, 300, 170, 245), "TAP AN EMPTY SEAT", "camera sees nobody", w("empty"), (1400, 740)),
    ]
    els: list = [file_tag(10, "CHEATING"), Spr(stamp("HOW DO YOU CHEAT?", RED, 52, 246), 1150, 100, w("cheating") - 0.1, "stamp", rot=-3)]
    for k, (pic, title, why, t, (x, y)) in enumerate(items):
        els.append(Spr(pic, x, y - 40, t - 0.3, "drop", rot=(-4, 3, -3, 4, -2)[k]))
        els.append(Spr(text_card([title, why], 380, 250 + k, TYPE(24), pad=16, lh=1.3), x, y + 140, t, "fade", rot=(2, -2, 1, -1, 2)[k]))
        els.append(Spr(stamp("BLOCKED", RED, 52, 260 + k), x + 150, y + 60, t + 0.9, "stamp", rot=-14))
    return Scene("cheating", base, els, T, (1.0, 1.05), (1056, 594), (1056, 570))


def s_trust(T: float) -> Scene:
    w = at("trust")
    base = board(25, [(P.newspaper(600, 760, 251, "PRIVACY\nFIRST"), 2000, 1080, 6)])
    rep, _ = P.report(900, 252)
    els = [
        file_tag(11, "TRUST"),
        Spr(P.laptop(330, still("lroom", 32)), 400, 330, 0.1, "drop", rot=-3),
        Spr(text_card(["A FACE, AS NUMBERS:", "[0.12, -0.48, 0.07,", "  0.31, -0.02, ...]"], 400, 253, TYPE(26)), 400, 600, w("numbers") - 0.2, "drop", rot=2),
        Spr(stamp("WIPED AFTER CLASS", RED, 44, 254), 420, 800, w("wiped") - 0.1, "stamp", rot=-7),
        Spr(text_card(["AUDIT LOG", "who changed what, and when", "(written by the database)"], 440, 255, TYPE(24)), 1060, 300, w("logged") - 0.3, "drop", rot=-2),
        Spr(stamp("LOGGED", BLUE, 50, 256), 1180, 420, w("logged") + 0.3, "stamp", rot=8),
        Spr(text_card(["APPEALS", "students can contest", "any decision"], 420, 257, TYPE(24)), 1040, 640, w("appeal") - 0.2, "drop", rot=2),
        Spr(rep, 1700, 300, w("reports") - 0.2, "drop", rot=4, s=0.36),
        Spr(text_card(["LOCAL AI REVIEW", "on the laptop (Ollama)", "recommends only"], 440, 258, TYPE(24)), 1680, 640, w("AI") - 0.2, "drop", rot=-2),
        Spr(stamp("PEOPLE DECIDE", GREEN, 52, 259), 1500, 840, w("People") - 0.1, "stamp", rot=-5),
    ]
    return Scene("trust", base, els, T, (1.0, 1.05), (1056, 594), (1056, 560))


BUILD = {"hook": s_hook, "question": s_question, "phones": s_phones, "architecture": s_architecture, "door": s_door,
         "zoom": s_zoom, "room": s_room, "cloud": s_cloud, "verify": s_verify, "exit": s_exit, "verdict": s_verdict,
         "cheating": s_cheating, "trust": s_trust, "pipeline": s_pipeline, "result": s_result}
