"""Timeline engine: animated collage elements on a board, a smooth float camera, and word captions."""
from __future__ import annotations

import math
from dataclasses import dataclass, field
from typing import Callable

import cv2
import numpy as np
from PIL import Image, ImageDraw

from collage import ease, ease_out, font

W, H, FPS = 1920, 1080, 30
BW, BH = 2112, 1188  # board is 10% larger than the screen so the camera can push in


@dataclass
class Spr:
    """A sprite on the board. anim: none, drop, stamp, fade, wipe, pop, slide_l/r/u/d."""
    spr: np.ndarray | None
    x: float
    y: float
    t0: float = 0.0
    anim: str = "drop"
    dur: float = 0.0
    rot: float = 0.0
    s: float = 1.0
    live: Callable[[float], np.ndarray] | None = None
    path: Callable[[float], tuple[float, float]] | None = None
    spin: float = 0.0
    t1: float = 1e9

    def __post_init__(self) -> None:
        if not self.dur:
            self.dur = {"stamp": 0.2, "wipe": 0.9, "none": 0.0, "fade": 0.5, "pop": 0.35}.get(self.anim, 0.5)

    @property
    def dynamic(self) -> bool:
        return self.live is not None or self.path is not None or self.spin != 0 or self.t1 < 1e8

    def done(self, t: float) -> bool:
        return not self.dynamic and t >= self.t0 + self.dur

    def draw(self, cv: np.ndarray, t: float) -> None:
        from collage import place
        if t < self.t0 or t >= self.t1:
            return
        p = 1.0 if self.dur <= 0 else min(1.0, (t - self.t0) / self.dur)
        spr = self.live(t - self.t0) if self.live else self.spr
        assert spr is not None
        x, y = self.path(t - self.t0) if self.path else (self.x, self.y)
        s, r, a = self.s, self.rot + self.spin * (t - self.t0), 1.0
        e = ease_out(p)
        if self.anim == "drop":
            s *= 1 + 0.14 * (1 - e)
            r += 5 * (1 - e)
            a = min(1.0, p * 2.2)
        elif self.anim == "stamp":
            s *= 1 + 0.9 * (1 - e)
            a = min(1.0, p * 2.5)
        elif self.anim == "pop":
            s *= 0.55 + 0.45 * (1 + 2.2 * (e - 1) ** 3 + 1.2 * (e - 1) ** 2) if p < 1 else 1
            a = min(1.0, p * 3)
        elif self.anim == "fade":
            a = e
        elif self.anim.startswith("slide"):
            dx, dy = {"slide_l": (-1, 0), "slide_r": (1, 0), "slide_u": (0, 1), "slide_d": (0, -1)}[self.anim]
            x += dx * 900 * (1 - e)
            y += dy * 1300 * (1 - e)
        elif self.anim == "wipe" and p < 1:
            spr = spr.copy()
            cut = int(spr.shape[1] * ease(p))
            spr[:, cut:] = 0
        place(cv, spr, x, y, s, r, a)


@dataclass
class Str:
    """Red string pinned between points, drawn progressively from t0 over dur (sags like real thread)."""
    pts: list[tuple[float, float]]
    t0: float
    dur: float = 0.8
    color: tuple[int, int, int] = (168, 22, 26)
    width: int = 4
    sag: float = 0.06
    pins: bool = True

    dynamic = False

    def done(self, t: float) -> bool:
        return t >= self.t0 + self.dur

    def poly(self) -> np.ndarray:
        out = []
        for (ax, ay), (bx, by) in zip(self.pts, self.pts[1:]):
            L = math.hypot(bx - ax, by - ay)
            for k in range(41):
                f = k / 40
                out.append((ax + (bx - ax) * f, ay + (by - ay) * f + 4 * self.sag * L * f * (1 - f)))
        return np.array(out, np.float32)

    def draw(self, cv: np.ndarray, t: float) -> None:
        if t < self.t0:
            return
        p = ease(min(1.0, (t - self.t0) / self.dur))
        pl = self.poly()
        seg = np.hypot(*np.diff(pl, axis=0).T)
        cum = np.concatenate([[0], np.cumsum(seg)])
        lim = cum[-1] * p
        k = int(np.searchsorted(cum, lim))
        pts = pl[:max(1, k)]
        if 0 < k < len(pl):
            f = (lim - cum[k - 1]) / max(seg[k - 1], 1e-6)
            pts = np.vstack([pl[:k], pl[k - 1] + (pl[k] - pl[k - 1]) * f])
        q = np.round(pts * 16).astype(np.int32)
        sh = (q + np.array([5 * 16, 7 * 16])).astype(np.int32)
        cv2.polylines(cv, [sh], False, (90, 80, 60), self.width, cv2.LINE_AA, shift=4)  # faint shadow
        cv2.polylines(cv, [q], False, self.color, self.width, cv2.LINE_AA, shift=4)
        if self.pins:
            for i, (x, y) in enumerate(self.pts):
                if i == 0 or p >= 1 or i < len(self.pts) - 1 and lim >= cum[min(len(cum) - 1, i * 41)]:
                    pin(cv, x, y)


def pin(cv: np.ndarray, x: float, y: float, r: int = 11) -> None:
    c = (int(round(x * 16)), int(round(y * 16)))
    cv2.circle(cv, (c[0] + 4 * 16, c[1] + 6 * 16), r * 16, (80, 70, 55), -1, cv2.LINE_AA, shift=4)
    cv2.circle(cv, c, r * 16, (190, 28, 30), -1, cv2.LINE_AA, shift=4)
    cv2.circle(cv, (c[0] - r * 5, c[1] - r * 5), r * 6, (245, 160, 150), -1, cv2.LINE_AA, shift=4)


@dataclass
class Glow:
    """Soft pulsing red highlight (like the glowing map region in the reference)."""
    x: float
    y: float
    r: float
    t0: float
    color: tuple[int, int, int] = (255, 60, 40)
    strength: float = 0.55
    dynamic = True
    _patch: np.ndarray | None = field(default=None, repr=False)

    def done(self, t: float) -> bool:
        return False

    def draw(self, cv: np.ndarray, t: float) -> None:
        if t < self.t0:
            return
        r = int(self.r)
        if self._patch is None:
            yy, xx = np.mgrid[-r:r, -r:r].astype(np.float32)
            self._patch = np.exp(-(xx ** 2 + yy ** 2) / (2 * (r / 2.6) ** 2))[..., None]
        k = ease((t - self.t0) / 0.6) * (0.78 + 0.22 * math.sin((t - self.t0) * 2.6)) * self.strength
        x0, y0 = int(self.x) - r, int(self.y) - r
        xa, ya, xb, yb = max(0, x0), max(0, y0), min(cv.shape[1], x0 + 2 * r), min(cv.shape[0], y0 + 2 * r)
        g = self._patch[ya - y0:yb - y0, xa - x0:xb - x0]
        roi = cv[ya:yb, xa:xb].astype(np.float32)
        col = np.array(self.color, np.float32)
        cv[ya:yb, xa:xb] = (roi + g * k * (col - roi * 0.35)).clip(0, 255).astype(np.uint8)


@dataclass
class Scene:
    sid: str
    base: np.ndarray
    els: list
    T: float
    z: tuple[float, float] = (1.0, 1.06)
    c0: tuple[float, float] = (BW / 2, BH / 2)
    c1: tuple[float, float] = (BW / 2, BH / 2)


def camera(board: np.ndarray, sc: Scene, t: float) -> np.ndarray:
    e = ease(t / sc.T)
    z = sc.z[0] + (sc.z[1] - sc.z[0]) * e
    S = W / BW * z
    cx = sc.c0[0] + (sc.c1[0] - sc.c0[0]) * e
    cy = sc.c0[1] + (sc.c1[1] - sc.c0[1]) * e
    hx, hy = W / 2 / S, H / 2 / S
    cx, cy = min(max(cx, hx), BW - hx), min(max(cy, hy), BH - hy)
    m = np.array([[S, 0, W / 2 - S * cx], [0, S, H / 2 - S * cy]], np.float32)
    return cv2.warpAffine(board, m, (W, H), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_REFLECT)


def render_scene(sc: Scene):
    """Yield frames (RGB uint8, W x H). Elements that finished animating are baked into a cache."""
    cache = sc.base.copy()
    k = 0
    for f in range(int(round(sc.T * FPS))):
        t = f / FPS
        while k < len(sc.els) and sc.els[k].done(t):
            sc.els[k].draw(cache, 1e6 if isinstance(sc.els[k], Str) else sc.els[k].t0 + sc.els[k].dur)
            k += 1
        board = cache.copy()
        for e in sc.els[k:]:
            e.draw(board, t)
        yield camera(board, sc, t)


# ---------- captions: uppercase, bold white, one key word in a blue box ----------

STOP = set("a an the and or of to in on at is it its by for with one two be are was what which then so if "
           "who where when every that this than into over about we our their they them as must only".split())
CAP_FONT = font("seguibl.ttf", 60)
BLUE_BOX = (38, 102, 230)


def chunk(words: list[dict]) -> list[list[dict]]:
    groups, g = [], []
    for i, w in enumerate(words):
        g.append(w)
        nxt = words[i + 1]["t"] if i + 1 < len(words) else None
        gap = (nxt - (w["t"] + w["d"])) if nxt is not None else 9
        chars = sum(len(x["w"]) + 1 for x in g)
        if gap > 0.22 or len(g) >= 4 or chars > 19:
            groups.append(g)
            g = []
    if g:
        groups.append(g)
    return groups


def key_index(g: list[dict], keys: set[str]) -> int | None:
    cands = [(i, w["w"]) for i, w in enumerate(g)]
    for i, w in cands:
        if w.lower().strip(".,?!:’'") in keys:
            return i
    best = [(len(w), i) for i, w in cands if w.lower() not in STOP and len(w) >= 5]
    return max(best)[1] if best else None


def caption_sprite(words: list[str], key: int | None) -> np.ndarray:
    d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    up = [w.upper() for w in words]
    space = d0.textlength(" ", font=CAP_FONT)
    widths = [d0.textlength(w, font=CAP_FONT) for w in up]
    lines, cur, cw = [], [], 0.0
    for i, w in enumerate(widths):
        if cur and cw + space + w > 1500:
            lines.append(cur)
            cur, cw = [], 0.0
        cur.append(i)
        cw += (space if len(cur) > 1 else 0) + w
    lines.append(cur)
    lh = 84
    im = Image.new("RGBA", (W, lh * len(lines) + 40), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for li, ln in enumerate(lines):
        tw = sum(widths[i] for i in ln) + space * (len(ln) - 1)
        x = (W - tw) / 2
        y = 20 + li * lh
        for i in ln:
            if i == key:
                d.rounded_rectangle((x - 12, y + 4, x + widths[i] + 12, y + lh - 6), radius=10, fill=(*BLUE_BOX, 255))
                d.text((x, y), up[i], font=CAP_FONT, fill=(255, 255, 255, 255))
            else:
                d.text((x, y), up[i], font=CAP_FONT, fill=(255, 255, 255, 255), stroke_width=6,
                       stroke_fill=(10, 10, 12, 255))
            x += widths[i] + space
    a = np.array(im).astype(np.float32)
    a[..., :3] *= a[..., 3:4] / 255
    return a.astype(np.uint8)


def overlay(frame: np.ndarray, spr: np.ndarray, y: int, a: float) -> None:
    h = spr.shape[0]
    roi = frame[y:y + h].astype(np.float32)
    al = spr[..., 3:4].astype(np.float32) / 255 * a
    frame[y:y + h] = (roi * (1 - al) + spr[..., :3].astype(np.float32) * a).clip(0, 255).astype(np.uint8)
