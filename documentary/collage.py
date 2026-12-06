"""Collage primitives: aged paper, photo prints, tape, stamps, notes, strings and sub-pixel placement.

Every sprite is premultiplied RGBA (uint8). `place` warps a sprite with a float affine matrix, so
slow moves and zooms never snap to whole pixels (that snapping is what made the first cut shake).
"""
from __future__ import annotations

import math

import cv2
import numpy as np
from PIL import Image, ImageDraw, ImageFont

FONT_DIR = "C:/Windows/Fonts/"
INK = (34, 31, 28)
RED = (176, 30, 30)
BLUE = (28, 60, 150)
GREEN = (24, 105, 58)
CARD = (246, 239, 220)


def font(name: str, size: int) -> ImageFont.FreeTypeFont:
    return ImageFont.truetype(FONT_DIR + name, size)


def TYPE(s: int) -> ImageFont.FreeTypeFont:  # noqa: N802 - typewriter
    return font("courbd.ttf", s)


def HEAD(s: int) -> ImageFont.FreeTypeFont:  # noqa: N802 - newspaper headline
    return font("georgiab.ttf", s)


def HAND(s: int) -> ImageFont.FreeTypeFont:  # noqa: N802 - handwriting
    return font("segoeprb.ttf", s)


def BOLD(s: int) -> ImageFont.FreeTypeFont:  # noqa: N802 - stamps
    return font("impact.ttf", s)


def ease(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return x * x * (3 - 2 * x)


def ease_out(x: float) -> float:
    x = min(1.0, max(0.0, x))
    return 1 - (1 - x) ** 3


def noise(h: int, w: int, scale: int, rng: np.random.Generator) -> np.ndarray:
    n = rng.normal(0, 1, (h // scale + 3, w // scale + 3)).astype(np.float32)
    return cv2.resize(n, (w, h), interpolation=cv2.INTER_CUBIC)


def paper(w: int, h: int, seed: int, base: tuple[int, int, int] = (226, 210, 178), grain: float = 5,
          edge: float = 0.22) -> np.ndarray:
    """Aged paper as RGB uint8: blotches, fibres, darker edges and a coffee ring or two."""
    rng = np.random.default_rng(seed)
    img = np.ones((h, w, 3), np.float32) * np.array(base, np.float32)
    for sc, amp in ((6, 7), (40, 9), (160, 8)):
        img += noise(h, w, sc, rng)[..., None] * amp
    img += rng.normal(0, grain, (h, w, 1)).astype(np.float32)
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    d = np.minimum(np.minimum(xx, w - 1 - xx), np.minimum(yy, h - 1 - yy)) / min(w, h)
    img *= (1 - edge + edge * np.clip(d * 7, 0, 1))[..., None]
    for _ in range(rng.integers(0, 3)):  # coffee rings
        cx, cy, r = rng.uniform(0.1, 0.9) * w, rng.uniform(0.1, 0.9) * h, rng.uniform(0.05, 0.12) * min(w, h)
        ring = np.exp(-((np.hypot(xx - cx, yy - cy) - r) ** 2) / (2 * (r * 0.06) ** 2))
        img -= ring[..., None] * np.array([18, 26, 34], np.float32)
    return np.clip(img, 0, 255).astype(np.uint8)


def torn_mask(h: int, w: int, rng: np.random.Generator, depth: float = 5, step: int = 7) -> np.ndarray:
    """Alpha (float 0..1) of a rectangle whose edges are slightly torn."""
    pts = []
    for (x0, y0, x1, y1) in ((0, 0, w, 0), (w, 0, w, h), (w, h, 0, h), (0, h, 0, 0)):
        n = max(2, int(math.hypot(x1 - x0, y1 - y0) / step))
        j = np.convolve(rng.uniform(0, depth, n + 4), np.ones(3) / 3, mode="same")[2:-2]
        nx, ny = (y1 - y0), -(x1 - x0)
        ln = math.hypot(nx, ny) or 1
        nx, ny = -nx / ln, -ny / ln  # inward normal
        for i in range(n):
            f = i / n
            pts.append((x0 + (x1 - x0) * f + nx * j[i], y0 + (y1 - y0) * f + ny * j[i]))
    m = np.zeros((h, w), np.uint8)
    cv2.fillPoly(m, [np.round(np.array(pts) * 16).astype(np.int32)], 255, cv2.LINE_AA, shift=4)
    return m.astype(np.float32) / 255


def rgba(rgb: np.ndarray, alpha: np.ndarray | float = 1.0) -> np.ndarray:
    a = np.broadcast_to(np.asarray(alpha, np.float32), rgb.shape[:2])
    return np.dstack([rgb.astype(np.float32), a * 255]).clip(0, 255).astype(np.uint8)


def over(dst: np.ndarray, src: np.ndarray, x: int, y: int) -> np.ndarray:
    """Straight-alpha src over straight-alpha dst at integer offset (sprite building only)."""
    h, w = src.shape[:2]
    d = dst[y:y + h, x:x + w].astype(np.float32) / 255
    s = src.astype(np.float32) / 255
    a = s[..., 3:4] + d[..., 3:4] * (1 - s[..., 3:4])
    rgb = (s[..., :3] * s[..., 3:4] + d[..., :3] * d[..., 3:4] * (1 - s[..., 3:4])) / np.maximum(a, 1e-6)
    dst[y:y + h, x:x + w] = (np.dstack([rgb, a]) * 255).clip(0, 255).astype(np.uint8)
    return dst


def shadow(spr: np.ndarray, off: tuple[int, int] = (9, 14), blur: int = 13, op: float = 0.5) -> np.ndarray:
    """Pad and add a soft drop shadow under a straight-alpha sprite."""
    h, w = spr.shape[:2]
    p = blur * 2 + max(abs(off[0]), abs(off[1]))
    out = np.zeros((h + 2 * p, w + 2 * p, 4), np.uint8)
    a = np.zeros(out.shape[:2], np.float32)
    a[p + off[1]:p + off[1] + h, p + off[0]:p + off[0] + w] = spr[..., 3] / 255
    a = cv2.GaussianBlur(a, (0, 0), blur) * op
    out[..., 3] = (a * 255).astype(np.uint8)
    return over(out, spr, p, p)


def pm(spr: np.ndarray) -> np.ndarray:
    """Straight -> premultiplied alpha."""
    out = spr.astype(np.float32)
    out[..., :3] *= out[..., 3:4] / 255
    return out.astype(np.uint8)


def from_pil(im: Image.Image) -> np.ndarray:
    return np.array(im.convert("RGBA"))


def place(canvas: np.ndarray, spr: np.ndarray, cx: float, cy: float, s: float = 1.0, rot: float = 0.0,
          a: float = 1.0) -> None:
    """Draw a premultiplied sprite centred at float (cx, cy), scaled and rotated (degrees), with opacity a."""
    if a <= 0.003:
        return
    h, w = spr.shape[:2]
    m = cv2.getRotationMatrix2D((w / 2, h / 2), rot, s)
    m[0, 2] += cx - w / 2
    m[1, 2] += cy - h / 2
    c = np.array([[0, 0, 1], [w, 0, 1], [0, h, 1], [w, h, 1]], np.float32) @ m.T
    x0, y0 = max(0, int(math.floor(c[:, 0].min()))), max(0, int(math.floor(c[:, 1].min())))
    x1 = min(canvas.shape[1], int(math.ceil(c[:, 0].max())) + 1)
    y1 = min(canvas.shape[0], int(math.ceil(c[:, 1].max())) + 1)
    if x1 <= x0 or y1 <= y0:
        return
    m[0, 2] -= x0
    m[1, 2] -= y0
    wp = cv2.warpAffine(spr, m, (x1 - x0, y1 - y0), flags=cv2.INTER_LINEAR, borderMode=cv2.BORDER_CONSTANT,
                        borderValue=(0, 0, 0, 0)).astype(np.float32)
    al = wp[..., 3:4] * (a / 255)
    roi = canvas[y0:y1, x0:x1].astype(np.float32)
    canvas[y0:y1, x0:x1] = (roi * (1 - al) + wp[..., :3] * a).clip(0, 255).astype(np.uint8)


# ---------- sprite makers (all return premultiplied RGBA) ----------

def tone(img: np.ndarray, mode: str) -> np.ndarray:
    if mode == "bw":
        g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32)
        g = np.clip((g - 128) * 1.18 + 128, 0, 255)
        return np.dstack([g, g, g]).astype(np.uint8)
    if mode == "sepia":
        g = cv2.cvtColor(img, cv2.COLOR_RGB2GRAY).astype(np.float32) / 255
        return (np.dstack([g * 240 + 10, g * 215 + 12, g * 170 + 14])).clip(0, 255).astype(np.uint8)
    if mode == "warm":
        f = img.astype(np.float32) * np.array([1.04, 1.0, 0.9])
        return f.clip(0, 255).astype(np.uint8)
    return img


def cover(img: np.ndarray, w: int, h: int, focus: tuple[float, float] = (0.5, 0.5)) -> np.ndarray:
    ih, iw = img.shape[:2]
    s = max(w / iw, h / ih)
    r = cv2.resize(img, (max(w, round(iw * s)), max(h, round(ih * s))), interpolation=cv2.INTER_AREA)
    x = int((r.shape[1] - w) * focus[0])
    y = int((r.shape[0] - h) * focus[1])
    return r[y:y + h, x:x + w]


def tape_strip(w: int, h: int, rng: np.random.Generator) -> np.ndarray:
    base = np.ones((h, w, 3), np.float32) * np.array([236, 226, 196], np.float32)
    base += noise(h, w, 4, rng)[..., None] * 6
    a = torn_mask(h, w, rng, depth=3.5, step=4) * 0.78
    return rgba(base.clip(0, 255).astype(np.uint8), a)


class PhotoFrame:
    """A taped photo print. `frame(img)` returns the sprite for any picture (used per video frame)."""

    def __init__(self, w: int, h: int, seed: int, border: int = 16, mode: str = "color", tapes: int = 2,
                 focus: tuple[float, float] = (0.5, 0.5)) -> None:
        rng = np.random.default_rng(seed)
        self.w, self.h, self.b, self.mode, self.focus = w, h, border, mode, focus
        fw, fh = w + 2 * border, h + 2 * border
        card = (np.ones((fh, fw, 3), np.float32) * np.array([243, 238, 226]) + noise(fh, fw, 5, rng)[..., None] * 4)
        frame = rgba(card.clip(0, 255).astype(np.uint8), torn_mask(fh, fw, rng, depth=3))
        self.pad = 34
        big = np.zeros((fh + 2 * self.pad, fw + 2 * self.pad, 4), np.uint8)
        over(big, frame, self.pad, self.pad)
        under = shadow(big)
        self.off = (under.shape[1] - big.shape[1]) // 2  # shadow() pads symmetrically
        self.under = under
        self.ix, self.iy = self.off + self.pad + border, self.off + self.pad + border
        tapes_l = np.zeros_like(under)
        spots = [(0.12, 0.0, -38), (0.88, 0.0, 34), (0.5, 1.0, 4), (0.05, 0.95, 40)][:tapes]
        for fx, fy, ang in spots:
            t = tape_strip(int(min(150, fw * 0.32)), 40, rng)
            t = from_pil(Image.fromarray(t).rotate(ang + rng.uniform(-6, 6), expand=True, resample=Image.BICUBIC))
            x = int(self.off + self.pad + fx * fw - t.shape[1] / 2)
            y = int(self.off + self.pad + fy * fh - t.shape[0] / 2)
            x, y = max(0, min(x, under.shape[1] - t.shape[1])), max(0, min(y, under.shape[0] - t.shape[0]))
            over(tapes_l, t, x, y)
        self.tapes = pm(tapes_l).astype(np.float32)
        self.under_pm = pm(under)

    def frame(self, img: np.ndarray) -> np.ndarray:
        pic = tone(cover(img, self.w, self.h, self.focus), self.mode)
        out = self.under_pm.copy()
        out[self.iy:self.iy + self.h, self.ix:self.ix + self.w, :3] = pic
        out[self.iy:self.iy + self.h, self.ix:self.ix + self.w, 3] = 255
        o = out.astype(np.float32)
        ta = self.tapes[..., 3:4] / 255
        return (self.tapes + o * (1 - ta)).clip(0, 255).astype(np.uint8)


def photo(img: np.ndarray, w: int, h: int, seed: int, **kw: object) -> np.ndarray:
    return PhotoFrame(w, h, seed, **kw).frame(img)  # type: ignore[arg-type]


def stamp(text: str, color: tuple[int, int, int], size: int, seed: int, box: bool = True,
          fnt: ImageFont.FreeTypeFont | None = None) -> np.ndarray:
    """Rubber-stamp text with a double border and uneven ink."""
    rng = np.random.default_rng(seed)
    f = fnt or BOLD(size)
    lines = text.split("\n")
    d0 = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    bbs = [d0.textbbox((0, 0), ln, font=f) for ln in lines]
    tw = max(b[2] - b[0] for b in bbs)
    lh = int(size * 1.08)
    pad = int(size * 0.38)
    w, h = tw + 2 * pad, lh * len(lines) + 2 * pad - int(size * 0.12)
    im = Image.new("RGBA", (w + 8, h + 8), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = (*color, 255)
    for i, (ln, b) in enumerate(zip(lines, bbs)):
        d.text((4 + pad + (tw - (b[2] - b[0])) / 2 - b[0], 4 + pad + i * lh - b[1]), ln, font=f, fill=col)
    if box:
        lw = max(3, size // 12)
        d.rounded_rectangle((4, 4, w + 3, h + 3), radius=size // 6, outline=col, width=lw)
        d.rounded_rectangle((4 + lw * 2, 4 + lw * 2, w + 3 - lw * 2, h + 3 - lw * 2), radius=size // 8,
                            outline=col, width=max(1, lw // 2))
    a = np.array(im).astype(np.float32)
    hh, ww = a.shape[:2]
    m = noise(hh, ww, 3, rng) + 0.7 * noise(hh, ww, 14, rng)
    a[..., 3] *= np.clip((m + 1.6) / 1.2, 0, 1) * 0.9
    return pm(a.clip(0, 255).astype(np.uint8))


def text_card(lines: list[str], w: int, seed: int, fnt: ImageFont.FreeTypeFont, color: tuple[int, int, int] = INK,
              bg: tuple[int, int, int] = CARD, pad: int = 30, ruled: bool = False, lh: float = 1.3,
              align: str = "left", head: tuple[str, ImageFont.FreeTypeFont] | None = None) -> np.ndarray:
    """A paper card / note with text (typewriter by default)."""
    rng = np.random.default_rng(seed)
    size = fnt.size
    hh = int(head[1].size * 1.5) if head else 0
    h = int(pad * 2 + hh + len(lines) * size * lh)
    base = (np.ones((h, w, 3), np.float32) * np.array(bg) + noise(h, w, 5, rng)[..., None] * 5
            + noise(h, w, 60, rng)[..., None] * 6).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(base).convert("RGBA")
    d = ImageDraw.Draw(im)
    y = pad
    if head:
        d.text((pad, y), head[0], font=head[1], fill=(*RED, 255))
        y += hh
    if ruled:
        for k in range(len(lines) + 1):
            yy = y + k * size * lh + size * 1.1
            d.line((pad - 10, yy, w - pad + 10, yy), fill=(150, 170, 200, 160), width=2)
    for i, ln in enumerate(lines):
        tw = d.textlength(ln, font=fnt)
        x = pad if align == "left" else (w - tw) / 2
        d.text((x, y + i * size * lh), ln, font=fnt, fill=(*color, 255))
    spr = np.array(im)
    spr[..., 3] = (torn_mask(h, w, rng, depth=3) * 255).astype(np.uint8)
    return pm(shadow(spr, off=(6, 10), blur=10, op=0.45))


def tag(text: str, seed: int, size: int = 30, bg: tuple[int, int, int] = (238, 232, 214)) -> np.ndarray:
    """Small typed paper label, like a museum tag."""
    f = TYPE(size)
    w = int(ImageDraw.Draw(Image.new("RGB", (4, 4))).textlength(text, font=f)) + 44
    return text_card([text], w, seed, f, pad=16, bg=bg, lh=1.0)


def hand(text: str, size: int, color: tuple[int, int, int] = RED, width: int | None = None) -> np.ndarray:
    """Handwritten ink (no paper)."""
    f = HAND(size)
    lines = text.split("\n")
    d0 = ImageDraw.Draw(Image.new("RGBA", (4, 4)))
    w = width or int(max(d0.textlength(ln, font=f) for ln in lines)) + 30
    h = int(len(lines) * size * 1.45) + 20
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    for i, ln in enumerate(lines):
        d.text((12, 6 + i * size * 1.45), ln, font=f, fill=(*color, 235))
    return pm(np.array(im))


def ink_path(pts: list[tuple[float, float]], color: tuple[int, int, int], width: int, pad: int = 20,
             head: bool = False) -> np.ndarray:
    """A hand-drawn ink line through points (local coords), optional arrow head at the end."""
    p = np.array(pts, np.float32)
    x0, y0 = p.min(0) - pad
    x1, y1 = p.max(0) + pad
    im = Image.new("RGBA", (int(x1 - x0), int(y1 - y0)), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    q = [(x - x0, y - y0) for x, y in pts]
    d.line(q, fill=(*color, 235), width=width, joint="curve")
    for x, y in (q[0], q[-1]):
        d.ellipse((x - width / 2, y - width / 2, x + width / 2, y + width / 2), fill=(*color, 235))
    if head:
        (ax, ay), (bx, by) = q[-2], q[-1]
        ang = math.atan2(by - ay, bx - ax)
        L = width * 4.5
        for s in (-1, 1):
            d.line((bx, by, bx - L * math.cos(ang + s * 0.5), by - L * math.sin(ang + s * 0.5)),
                   fill=(*color, 235), width=width)
    return pm(np.array(im))


def checkmark(size: int, color: tuple[int, int, int] = RED) -> np.ndarray:
    s = size
    return ink_path([(0, s * 0.55), (s * 0.35, s * 0.9), (s, 0)], color, max(5, s // 9))


def circle_scribble(w: int, h: int, color: tuple[int, int, int] = RED, seed: int = 0) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.linspace(0, 2 * math.pi * 1.12, 90)
    r = 1 + 0.03 * np.sin(t * 3 + rng.uniform(0, 6))
    pts = list(zip(w / 2 + w / 2 * r * np.cos(t), h / 2 + h / 2 * r * np.sin(t)))
    return ink_path(pts, color, 6)
