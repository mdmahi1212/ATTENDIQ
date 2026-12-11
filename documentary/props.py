"""Project props drawn for the documentary: register, floor plan, phones, laptop, cloud, gear, report."""
from __future__ import annotations

import math

import numpy as np
from PIL import Image, ImageDraw

from collage import (BLUE, CARD, GREEN, HAND, HEAD, INK, RED, TYPE, BOLD, font, from_pil, noise, paper, pm,
                     rgba, shadow, torn_mask)

NAMES = ["Fahad", "Sourav", "Refat", "Tanim", "Nahid", "Jidan", "Fahim", "Mahi"]
# the real live test (session 65bf7922): what AttendIQ decided, all eight matched the truth
RESULT = [("Fahad", "PRESENT", "door"), ("Sourav", "PRESENT", "room camera"), ("Refat", "PRESENT", "room camera"),
          ("Tanim", "PRESENT", "room camera"), ("Nahid", "ABSENT", "left, no return"),
          ("Jidan", "ABSENT", "left, no return"), ("Fahim", "ABSENT", "never came"), ("Mahi", "ABSENT", "never came")]


def sheet(w: int, h: int, seed: int, base: tuple[int, int, int] = (236, 228, 208)) -> Image.Image:
    return Image.fromarray(paper(w, h, seed, base=base, grain=3, edge=0.12)).convert("RGBA")


def finish(im: Image.Image, seed: int, depth: float = 4, sh: bool = True) -> np.ndarray:
    a = np.array(im)
    rng = np.random.default_rng(seed)
    a[..., 3] = (torn_mask(a.shape[0], a.shape[1], rng, depth=depth) * a[..., 3]).astype(np.uint8)
    return pm(shadow(a) if sh else a)


def newspaper(w: int, h: int, seed: int, headline: str, sub: str = "") -> np.ndarray:
    """Old newspaper page: masthead, headline, grey text columns, a halftone picture block."""
    rng = np.random.default_rng(seed)
    im = sheet(w, h, seed, base=(222, 214, 192))
    d = ImageDraw.Draw(im)
    d.text((30, 18), "THE CAMPUS GAZETTE", font=HEAD(int(w * 0.07)), fill=(40, 36, 32, 255))
    d.line((24, 22 + w * 0.09, w - 24, 22 + w * 0.09), fill=(40, 36, 32, 255), width=3)
    y = int(40 + w * 0.1)
    hf = HEAD(int(w * 0.075))
    for ln in headline.split("\n"):
        d.text((30, y), ln, font=hf, fill=(30, 28, 26, 255))
        y += int(w * 0.088)
    if sub:
        d.text((30, y), sub, font=font("georgiai.ttf", int(w * 0.035)), fill=(60, 55, 50, 255))
        y += int(w * 0.06)
    cols = 3
    cw = (w - 60 - (cols - 1) * 18) / cols
    for c in range(cols):
        x = 30 + c * (cw + 18)
        yy = y + 10
        if c == 1:
            blk = (x, yy, x + cw, yy + cw * 0.8)
            g = (noise(int(cw * 0.8), int(cw), 9, rng) * 40 + 120).clip(0, 255).astype(np.uint8)
            im.paste(Image.fromarray(g).convert("RGBA"), (int(x), int(yy)))
            d.rectangle(blk, outline=(60, 55, 50, 255), width=2)
            yy += cw * 0.8 + 14
        while yy < h - 30:
            lw = cw * (rng.uniform(0.75, 1.0) if rng.random() > 0.12 else rng.uniform(0.3, 0.6))
            d.line((x, yy, x + lw, yy), fill=(95, 88, 80, 200), width=4)
            yy += 11
    return finish(im, seed)


def graph_paper(w: int, h: int, seed: int) -> np.ndarray:
    im = sheet(w, h, seed, base=(232, 230, 214))
    d = ImageDraw.Draw(im)
    for x in range(0, w, 24):
        d.line((x, 0, x, h), fill=(120, 160, 170, 90 if x % 120 else 150), width=1)
    for y in range(0, h, 24):
        d.line((0, y, w, y), fill=(120, 160, 170, 90 if y % 120 else 150), width=1)
    return finish(im, seed)


def ledger(w: int, seed: int) -> np.ndarray:
    """Paper attendance register with ticks; row 9 is a suspicious signature."""
    rows = NAMES + ["Student 09", "Student 10"]
    rh = 64
    h = 190 + rh * len(rows) + 50
    im = sheet(w, h, seed, base=(238, 230, 205))
    d = ImageDraw.Draw(im)
    d.text((40, 34), "ATTENDANCE REGISTER", font=HEAD(46), fill=(*INK, 255))
    d.text((40, 92), "IoT course  ·  Room 304  ·  Week 12", font=TYPE(24), fill=(80, 70, 60, 255))
    top = 160
    days = ["Mon", "Wed", "Fri"]
    x_days = [w - 330 + i * 105 for i in range(3)]
    for x, dd in zip(x_days, days):
        d.text((x + 18, top - 4), dd, font=TYPE(24), fill=(80, 70, 60, 255))
    d.line((30, top + 30, w - 30, top + 30), fill=(140, 40, 40, 255), width=3)
    rng = np.random.default_rng(seed)
    for i, n in enumerate(rows):
        y = top + 36 + i * rh
        d.line((30, y + rh, w - 30, y + rh), fill=(130, 150, 190, 200), width=2)
        d.text((44, y + 12), f"{i + 1:02d}  {n}", font=TYPE(32), fill=(*INK, 255))
        for k, x in enumerate(x_days):
            d.line((x, y, x, y + rh), fill=(130, 150, 190, 200), width=2)
            if rng.random() < 0.72 or i == 8:
                cx, cy = x + 52, y + rh / 2
                d.line((cx - 16, cy, cx - 4, cy + 14, cx + 18, cy - 16), fill=(30, 50, 120, 255), width=5)
    return finish(im, seed)


def silhouette(w: int, h: int, seed: int) -> np.ndarray:
    """A 'who?' photo: dark figure outline with a question mark."""
    im = Image.new("RGBA", (w, h), (205, 200, 190, 255))
    d = ImageDraw.Draw(im)
    d.ellipse((w * 0.33, h * 0.16, w * 0.67, h * 0.5), fill=(55, 52, 50, 255))
    d.rounded_rectangle((w * 0.15, h * 0.52, w * 0.85, h * 1.15), radius=int(w * 0.3), fill=(55, 52, 50, 255))
    f = font("georgiab.ttf", int(h * 0.3))
    d.text((w * 0.5, h * 0.36), "?", font=f, fill=(235, 230, 220, 255), anchor="mm")
    return np.array(im)[..., :3]


def floorplan(w: int, h: int, seed: int) -> tuple[np.ndarray, dict[str, tuple[float, float]]]:
    """Drafting-style plan of the classroom; returns sprite and key points (sprite-local coords)."""
    im = sheet(w, h, seed, base=(226, 222, 204))
    d = ImageDraw.Draw(im)
    navy = (36, 52, 96, 255)
    for x in range(0, w, 30):
        d.line((x, 0, x, h), fill=(110, 130, 160, 50), width=1)
    for y in range(0, h, 30):
        d.line((0, y, w, y), fill=(110, 130, 160, 50), width=1)
    m = 70
    rx0, ry0, rx1, ry1 = m, m + 60, w - m, h - m
    d.text((m, 24), "ROOM 304  ·  PLAN", font=TYPE(30), fill=navy)
    d.rectangle((rx0, ry0, rx1, ry1), outline=navy, width=7)
    door_y0, door_y1 = ry0 + 40, ry0 + 180  # the door is in the front corner, beside the board (user, 2026-12-12)
    d.line((rx0, door_y0, rx0, door_y1), fill=(226, 222, 204, 255), width=11)
    d.arc((rx0 - 140, door_y0 - 140 + 140, rx0 + 140, door_y1 + 0 + 140 - 0), 270, 360, fill=navy, width=3)
    d.text((rx0 + 14, door_y1 + 10), "DOOR", font=TYPE(26), fill=navy)
    d.rectangle(((rx0 + rx1) / 2 - 180, ry0 + 18, (rx0 + rx1) / 2 + 180, ry0 + 34), fill=navy)
    d.text(((rx0 + rx1) / 2 - 60, ry0 + 42), "BOARD", font=TYPE(24), fill=navy)
    cols, rows_n = (6, 4) if w > h else (4, 6)
    for r in range(rows_n):
        for c in range(cols):
            x = rx0 + 150 + c * (rx1 - rx0 - 220) / (cols - 1) - 40
            y = ry0 + 190 + r * (ry1 - ry0 - 330) / (rows_n - 1)
            d.rectangle((x, y, x + 80, y + 36), outline=navy, width=3)
            d.ellipse((x + 24, y + 44, x + 56, y + 76), outline=navy, width=3)
    pts = {"door": (rx0 + 20, (door_y0 + door_y1) / 2), "front": ((rx0 + rx1) / 2 + 250, ry0 + 60),
           "laptop": (rx1 - 120, ry1 - 150)}
    return finish(im, seed), pts


def phone(w: int, screen: np.ndarray | None = None, seed: int = 0, label: str = "") -> np.ndarray:
    """A smartphone seen from the front; `screen` (RGB) fills the display."""
    h = int(w * 2.05)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=int(w * 0.14), fill=(26, 26, 30, 255))
    d.rounded_rectangle((3, 3, w - 4, h - 4), radius=int(w * 0.13), outline=(90, 90, 100, 255), width=2)
    b = int(w * 0.055)
    sx0, sy0, sx1, sy1 = b, int(b * 1.6), w - b, h - int(b * 1.6)
    if screen is not None:
        from collage import cover
        scr = Image.fromarray(cover(screen, sx1 - sx0, sy1 - sy0)).convert("RGBA")
        mask = Image.new("L", scr.size, 0)
        ImageDraw.Draw(mask).rounded_rectangle((0, 0, scr.size[0] - 1, scr.size[1] - 1), radius=int(w * 0.09),
                                               fill=255)
        im.paste(scr, (sx0, sy0), mask)
    else:
        d.rounded_rectangle((sx0, sy0, sx1, sy1), radius=int(w * 0.09), fill=(40, 44, 52, 255))
    d.rounded_rectangle((w / 2 - w * 0.12, sy0 + 10, w / 2 + w * 0.12, sy0 + 10 + w * 0.06),
                        radius=int(w * 0.03), fill=(10, 10, 12, 255))
    if label:
        d.text((w / 2, sy1 - 40), label, font=TYPE(max(14, w // 12)), fill=(255, 255, 255, 230), anchor="mm")
    return pm(shadow(np.array(im), off=(8, 12), blur=12, op=0.5))


def laptop(w: int, screen: np.ndarray | None = None) -> np.ndarray:
    h = int(w * 0.72)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    sw, sh = int(w * 0.8), int(h * 0.72)
    x0 = (w - sw) // 2
    d.rounded_rectangle((x0, 0, x0 + sw, sh), radius=16, fill=(30, 30, 34, 255))
    if screen is not None:
        from collage import cover
        im.paste(Image.fromarray(cover(screen, sw - 28, sh - 30)).convert("RGBA"), (x0 + 14, 14))
    d.polygon([(x0 - 30, sh + 4), (x0 + sw + 30, sh + 4), (w - 1, h - 14), (0, h - 14)], fill=(150, 152, 158, 255))
    d.rounded_rectangle((0, h - 16, w - 1, h - 1), radius=8, fill=(110, 112, 118, 255))
    d.rounded_rectangle((w / 2 - 50, h - 34, w / 2 + 50, h - 22), radius=5, fill=(120, 122, 128, 255))
    return pm(shadow(np.array(im)))


def cloud_note(w: int, seed: int) -> np.ndarray:
    h = int(w * 0.8)
    im = sheet(w, h, seed, base=(240, 236, 222))
    d = ImageDraw.Draw(im)
    cx, cy = w / 2, h * 0.45
    for (dx, dy, r) in ((-0.22, 0.05, 0.17), (0.0, -0.08, 0.22), (0.22, 0.04, 0.17), (0.0, 0.1, 0.18)):
        d.ellipse((cx + (dx - r) * w, cy + (dy - r) * w, cx + (dx + r) * w, cy + (dy + r) * w),
                  outline=(*BLUE, 255), width=7)
    d.rectangle((cx - 0.3 * w, cy + 0.02 * w, cx + 0.3 * w, cy + 0.12 * w), fill=(240, 236, 222, 255))
    d.line((cx - 0.38 * w, cy + 0.27 * w - 0.12 * w, cx + 0.38 * w, cy + 0.15 * w), fill=(*BLUE, 255), width=7)
    d.text((cx, h * 0.83), "THE CLOUD", font=HAND(int(w * 0.09)), fill=(*BLUE, 255), anchor="mm")
    return finish(im, seed)


def gear(r: int, color: tuple[int, int, int] = (70, 66, 60)) -> np.ndarray:
    s = int(r * 2.4)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s / 2
    pts = []
    n = 12
    for k in range(n * 4):
        ang = k / (n * 4) * 2 * math.pi
        rr = r * (1.0 if (k % 4) in (1, 2) else 0.8)
        pts.append((c + rr * math.cos(ang), c + rr * math.sin(ang)))
    d.polygon(pts, fill=(*color, 255))
    d.ellipse((c - r * 0.32, c - r * 0.32, c + r * 0.32, c + r * 0.32), fill=(0, 0, 0, 0))
    d.ellipse((c - r * 0.55, c - r * 0.55, c + r * 0.55, c + r * 0.55), outline=(40, 38, 34, 255), width=4)
    return pm(shadow(np.array(im), off=(5, 8), blur=8, op=0.45))


def envelope(w: int, text: str = "event") -> np.ndarray:
    h = int(w * 0.62)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w - 1, h - 1), fill=(236, 226, 200, 255), outline=(120, 100, 80, 255), width=2)
    d.line((0, 0, w / 2, h * 0.55, w - 1, 0), fill=(120, 100, 80, 255), width=3)
    d.ellipse((w / 2 - 11, h * 0.55 - 11, w / 2 + 11, h * 0.55 + 11), fill=(*RED, 255))
    d.text((w / 2, h * 0.82), text, font=TYPE(max(12, w // 9)), fill=(60, 50, 40, 255), anchor="mm")
    return pm(shadow(np.array(im), off=(4, 6), blur=6, op=0.4))


def qr(n: int, seed: int) -> np.ndarray:
    """QR-like pattern (illustration only: finder squares + random modules)."""
    rng = np.random.default_rng(seed)
    g = rng.random((25, 25)) > 0.52
    for (x, y) in ((0, 0), (18, 0), (0, 18)):
        g[y:y + 7, x:x + 7] = False
        g[y:y + 7, x] = g[y:y + 7, x + 6] = True
        g[y, x:x + 7] = g[y + 6, x:x + 7] = True
        g[y + 2:y + 5, x + 2:x + 5] = True
    img = np.where(g, 15, 250).astype(np.uint8)
    img = np.pad(img, 2, constant_values=250)
    import cv2
    return np.dstack([cv2.resize(img, (n, n), interpolation=cv2.INTER_NEAREST)] * 3)


def app_screen(w: int, h: int, step: int, face: np.ndarray) -> np.ndarray:
    """The student's 'Verify now' screen: 0 face, 1 liveness (blink), 2 room code."""
    im = Image.new("RGB", (w, h), (246, 247, 250))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, int(h * 0.1)), fill=(37, 99, 235))
    d.text((w / 2, h * 0.055), "AttendIQ · Verify now", font=font("segoeuib.ttf", int(w * 0.065)),
           fill=(255, 255, 255), anchor="mm")
    titles = ["1  Your face", "2  Liveness: blink", "3  Tap your seat", "Backup: room code"]
    d.text((w / 2, h * 0.15), titles[step], font=font("segoeuib.ttf", int(w * 0.075)), fill=(20, 24, 32), anchor="mm")
    if step < 2:
        from collage import cover
        fw, fh = int(w * 0.7), int(h * 0.5)
        f = Image.fromarray(cover(face, fw, fh, (0.5, 0.35)))
        m = Image.new("L", (fw, fh), 0)
        ImageDraw.Draw(m).ellipse((0, 0, fw - 1, fh - 1), fill=255)
        im.paste(f, ((w - fw) // 2, int(h * 0.22)), m)
        d.ellipse(((w - fw) // 2, int(h * 0.22), (w + fw) // 2, int(h * 0.22) + fh), outline=(34, 197, 94), width=8)
        msg = "Hold still…  match 0.71" if step == 0 else "Blink now  ✓"
    else:
        q = int(w * 0.62)
        im.paste(Image.fromarray(qr(q, 7)), ((w - q) // 2, int(h * 0.24)))
        msg = "Code changes every 20 s"
    d.text((w / 2, h * 0.8), msg, font=font("segoeui.ttf", int(w * 0.06)), fill=(60, 66, 80), anchor="mm")
    dots = [(w / 2 - 90 + k * 60, h * 0.9) for k in range(4)]
    for k, (x, y) in enumerate(dots):
        col = (34, 197, 94) if k <= step else (200, 205, 215)
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=col)
    return np.array(im)


def report(w: int, seed: int) -> tuple[np.ndarray, list[float]]:
    """The class report sheet (real live test result). Returns sprite and the y of each row (local)."""
    rh = 92
    h = 250 + rh * len(RESULT) + 60
    im = sheet(w, h, seed, base=(241, 236, 220))
    d = ImageDraw.Draw(im)
    d.text((44, 36), "CLASS REPORT", font=HEAD(54), fill=(*INK, 255))
    d.text((44, 104), "Live test  ·  8 students  ·  Dec 2026", font=TYPE(26), fill=(90, 80, 70, 255))
    d.text((44, 176), "STUDENT", font=TYPE(24), fill=(120, 40, 40, 255))
    d.text((300, 176), "HOW THE SYSTEM KNEW", font=TYPE(24), fill=(120, 40, 40, 255))
    d.line((36, 212, w - 36, 212), fill=(120, 40, 40, 255), width=3)
    ys = []
    for i, (n, st, why) in enumerate(RESULT):
        y = 222 + i * rh
        d.text((44, y + 22), n, font=TYPE(38), fill=(*INK, 255))
        d.text((300, y + 30), why, font=TYPE(26), fill=(80, 72, 64, 255))
        d.line((36, y + rh, w - 36, y + rh), fill=(170, 160, 140, 200), width=2)
        ys.append(y + rh / 2)
    return finish(im, seed), ys


def folder(w: int, h: int, seed: int, title: str) -> np.ndarray:
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    col = (214, 180, 120, 255)
    d.rounded_rectangle((0, 50, w - 1, h - 1), radius=14, fill=col)
    d.rounded_rectangle((30, 0, 360, 80), radius=14, fill=col)
    base = np.array(im)
    rng = np.random.default_rng(seed)
    tex = noise(h, w, 6, rng) * 6 + noise(h, w, 80, rng) * 10
    base[..., :3] = (base[..., :3].astype(np.float32) + tex[..., None]).clip(0, 255).astype(np.uint8)
    im = Image.fromarray(base)
    d = ImageDraw.Draw(im)
    d.text((56, 14), title, font=TYPE(34), fill=(60, 40, 20, 255))
    return pm(shadow(np.array(im)))


def title_card(w: int, seed: int) -> np.ndarray:
    h = int(w * 0.62)
    im = sheet(w, h, seed, base=(244, 240, 228))
    d = ImageDraw.Draw(im)
    d.rectangle((26, 26, w - 26, h - 26), outline=(*INK, 255), width=4)
    d.text((w / 2, h * 0.36), "AttendIQ", font=HEAD(int(w * 0.17)), fill=(*INK, 255), anchor="mm")
    d.line((w * 0.25, h * 0.55, w * 0.75, h * 0.55), fill=(*RED, 255), width=4)
    d.text((w / 2, h * 0.68), "Attendance that asks for proof.", font=font("georgiai.ttf", int(w * 0.055)),
           fill=(60, 54, 48, 255), anchor="mm")
    d.text((w / 2, h * 0.83), "IoT course project  ·  2026", font=TYPE(int(w * 0.035)), fill=(110, 100, 90, 255),
           anchor="mm")
    return finish(im, seed)


def stopwatch(r: int) -> np.ndarray:
    s = int(r * 2.6)
    im = Image.new("RGBA", (s, s), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = s / 2
    d.rectangle((c - r * 0.16, c - r * 1.22, c + r * 0.16, c - r * 0.98), fill=(60, 60, 64, 255))
    d.ellipse((c - r, c - r, c + r, c + r), fill=(240, 236, 226, 255), outline=(50, 50, 54, 255), width=10)
    for k in range(12):
        a = k / 12 * 2 * math.pi
        d.line((c + 0.78 * r * math.sin(a), c - 0.78 * r * math.cos(a), c + 0.9 * r * math.sin(a),
                c - 0.9 * r * math.cos(a)), fill=(50, 50, 54, 255), width=4)
    d.pieslice((c - r * 0.7, c - r * 0.7, c + r * 0.7, c + r * 0.7), -90, -90 + 120, fill=(*RED, 120))
    d.line((c, c, c + 0.6 * r * math.sin(2 * math.pi / 3), c - 0.6 * r * math.cos(2 * math.pi / 3)),
           fill=(*RED, 255), width=6)
    d.text((c, c + r * 0.42), "20 s", font=BOLD(int(r * 0.32)), fill=(50, 50, 54, 255), anchor="mm")
    return pm(shadow(np.array(im)))


def film_strip(frames: list[np.ndarray], labels: list[str], fw: int) -> np.ndarray:
    from collage import cover
    fh = int(fw * 0.62)
    n = len(frames)
    w, h = n * (fw + 16) + 16, fh + 96
    im = Image.new("RGBA", (w, h), (24, 22, 20, 255))
    d = ImageDraw.Draw(im)
    for k in range(0, w, 34):
        d.rounded_rectangle((k + 8, 10, k + 26, 24), radius=3, fill=(220, 215, 200, 255))
        d.rounded_rectangle((k + 8, h - 24, k + 26, h - 10), radius=3, fill=(220, 215, 200, 255))
    for i, (f, lb) in enumerate(zip(frames, labels)):
        x = 16 + i * (fw + 16)
        im.paste(Image.fromarray(cover(f, fw, fh)).convert("RGBA"), (x, 34))
        d.text((x + 8, 40), lb, font=TYPE(22), fill=(255, 230, 120, 255))
    return pm(shadow(np.array(im)))


_unused = (CARD, GREEN, from_pil, rgba)


# ---------- props added for the full-feature cut ----------

ROOM_PEOPLE = [(0.30, 0.68), (0.56, 0.70), (0.63, 0.57), (0.61, 0.47)]  # people in assets/room_end.jpg (x, y of 0..1)
YOU = 1  # the student who taps their seat


def checkin_screen(w: int, h: int) -> np.ndarray:
    """A generic campus check-in app (no real brand): Bluetooth beacon + location = 'checked in'."""
    im = Image.new("RGB", (w, h), (244, 246, 250))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, int(h * 0.1)), fill=(90, 96, 110))
    d.text((w / 2, h * 0.055), "Campus Check-in", font=font("segoeuib.ttf", int(w * 0.07)), fill=(255, 255, 255), anchor="mm")
    d.text((w / 2, h * 0.17), "IoT · Room 304 · 10:00", font=font("segoeui.ttf", int(w * 0.06)), fill=(60, 66, 80), anchor="mm")
    rows = [("Bluetooth beacon", "found"), ("Location", "in building"), ("Wi-Fi", "campus")]
    for i, (a, b) in enumerate(rows):
        y = h * (0.28 + i * 0.1)
        d.rounded_rectangle((w * 0.07, y - h * 0.04, w * 0.93, y + h * 0.04), radius=14, fill=(255, 255, 255), outline=(220, 224, 232))
        d.text((w * 0.12, y), a, font=font("segoeuib.ttf", int(w * 0.055)), fill=(30, 34, 44), anchor="lm")
        d.text((w * 0.88, y), b, font=font("segoeui.ttf", int(w * 0.05)), fill=(22, 150, 80), anchor="rm")
    d.rounded_rectangle((w * 0.12, h * 0.62, w * 0.88, h * 0.74), radius=24, fill=(34, 170, 90))
    d.text((w / 2, h * 0.68), "Checked in", font=font("segoeuib.ttf", int(w * 0.085)), fill=(255, 255, 255), anchor="mm")
    d.text((w / 2, h * 0.82), "…but is it really you?", font=font("segoeuii.ttf", int(w * 0.055)), fill=(150, 60, 60), anchor="mm")
    return np.array(im)


def cctv(w: int) -> np.ndarray:
    """A bullet CCTV camera with a big zoom lens on a wall mount."""
    h = int(w * 0.75)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((w * 0.62, h * 0.45, w * 0.7, h * 0.85), fill=(150, 152, 158, 255))
    d.rounded_rectangle((w * 0.5, h * 0.82, w * 0.86, h * 0.95), radius=8, fill=(120, 122, 128, 255))
    d.rounded_rectangle((w * 0.08, h * 0.12, w * 0.92, h * 0.52), radius=int(h * 0.1), fill=(236, 236, 232, 255),
                        outline=(150, 150, 150, 255), width=3)
    d.polygon([(w * 0.02, h * 0.06), (w * 0.95, h * 0.06), (w * 0.95, h * 0.16), (w * 0.02, h * 0.16)], fill=(215, 215, 212, 255))
    d.ellipse((w * 0.0, h * 0.13, w * 0.2, h * 0.51), fill=(30, 32, 38, 255))
    d.ellipse((w * 0.03, h * 0.19, w * 0.17, h * 0.45), fill=(40, 60, 110, 255))
    d.ellipse((w * 0.06, h * 0.23, w * 0.11, h * 0.31), fill=(200, 220, 255, 255))
    d.text((w * 0.55, h * 0.32), "4K · 30x ZOOM", font=font("segoeuib.ttf", int(w * 0.065)), fill=(70, 70, 76, 255), anchor="mm")
    return pm(shadow(np.array(im), off=(6, 10), blur=10, op=0.45))


def fov(length: int, spread: float, color: tuple[int, int, int] = (230, 70, 50)) -> np.ndarray:
    """A camera's field of view seen from above: a soft wedge pointing right, apex at the sprite centre."""
    im = Image.new("RGBA", (2 * length, 2 * length), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    c = length
    a = math.radians(spread / 2)
    tip = [(c, c), (c + length * math.cos(a), c - length * math.sin(a)), (c + length * math.cos(a), c + length * math.sin(a))]
    d.polygon(tip, fill=(*color, 70))
    d.line([tip[0], tip[1]], fill=(*color, 200), width=3)
    d.line([tip[0], tip[2]], fill=(*color, 200), width=3)
    return pm(np.array(im))


def door_light(w: int, color: tuple[int, int, int] | None) -> np.ndarray:
    """The ESP32 door light box: off, green (marked) or red (please verify)."""
    h = int(w * 1.25)
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((0, 0, w - 1, h - 1), radius=16, fill=(40, 42, 48, 255))
    c = color or (70, 72, 78)
    r = w * 0.3
    cx, cy = w / 2, h * 0.42
    if color:
        for k in range(6, 0, -1):
            rr = r * (1 + k * 0.12)
            d.ellipse((cx - rr, cy - rr, cx + rr, cy + rr), fill=(*c, 30))
    d.ellipse((cx - r, cy - r, cx + r, cy + r), fill=(*c, 255))
    d.text((cx, h * 0.83), "ESP32", font=TYPE(int(w * 0.14)), fill=(200, 200, 205, 255), anchor="mm")
    return pm(shadow(np.array(im), off=(6, 10), blur=10, op=0.45))


def magnifier(crop: np.ndarray, r: int, sharp: bool) -> np.ndarray:
    """A round lens showing an enlarged crop (sharp = optical, else soft digital upscale)."""
    import cv2
    s = 2 * r
    small = crop if sharp else cv2.resize(crop, (max(8, crop.shape[1] // 3), max(8, crop.shape[0] // 3)), interpolation=cv2.INTER_AREA)
    big = cv2.resize(small, (s, s), interpolation=cv2.INTER_CUBIC if sharp else cv2.INTER_LINEAR)
    pad = int(r * 0.9)
    W2 = s + pad + 40
    im = Image.new("RGBA", (W2, W2), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.line((s - 10, s - 10, W2 - 20, W2 - 20), fill=(60, 44, 30, 255), width=int(r * 0.22))
    m = Image.new("L", (s, s), 0)
    ImageDraw.Draw(m).ellipse((0, 0, s - 1, s - 1), fill=255)
    im.paste(Image.fromarray(big).convert("RGBA"), (10, 10), m)
    d.ellipse((6, 6, s + 14, s + 14), outline=(50, 50, 54, 255), width=int(r * 0.09))
    return pm(shadow(np.array(im), off=(6, 10), blur=10, op=0.45))


def overlay_boxes(img: np.ndarray, boxes: list[tuple[float, float, float, float, tuple[int, int, int], str]],
                  dashed: bool = False) -> np.ndarray:
    """Draw labelled boxes (x0, y0, x1, y1 as 0..1) on a copy of an image."""
    import cv2
    out = img.copy()
    hh, ww = out.shape[:2]
    lw = max(3, ww // 300)
    for x0, y0, x1, y1, col, label in boxes:
        p0, p1 = (int(x0 * ww), int(y0 * hh)), (int(x1 * ww), int(y1 * hh))
        cv2.rectangle(out, p0, p1, col, lw, cv2.LINE_AA)
        if label:
            (tw, th), _ = cv2.getTextSize(label, cv2.FONT_HERSHEY_SIMPLEX, ww / 1400, 2)
            cv2.rectangle(out, (p0[0], p0[1] - th - 12), (p0[0] + tw + 10, p0[1]), col, -1)
            cv2.putText(out, label, (p0[0] + 5, p0[1] - 7), cv2.FONT_HERSHEY_SIMPLEX, ww / 1400, (255, 255, 255), 2, cv2.LINE_AA)
    return out


def grid_lines(img: np.ndarray, n: int = 2) -> np.ndarray:
    import cv2
    out = img.copy()
    hh, ww = out.shape[:2]
    for k in range(1, n):
        for i in range(0, hh, 28):
            cv2.line(out, (ww * k // n, i), (ww * k // n, i + 16), (255, 210, 40), 5)
        for i in range(0, ww, 28):
            cv2.line(out, (i, hh * k // n), (i + 16, hh * k // n), (255, 210, 40), 5)
    return out


def seat_screen(w: int, h: int, room: np.ndarray) -> np.ndarray:
    """Self-verify step 3: tap your seat on the room camera's map."""
    from collage import cover
    im = Image.new("RGB", (w, h), (246, 247, 250))
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, w, int(h * 0.1)), fill=(37, 99, 235))
    d.text((w / 2, h * 0.055), "AttendIQ · Verify now", font=font("segoeuib.ttf", int(w * 0.065)), fill=(255, 255, 255), anchor="mm")
    d.text((w / 2, h * 0.15), "3  Tap your seat", font=font("segoeuib.ttf", int(w * 0.075)), fill=(20, 24, 32), anchor="mm")
    pw, ph = int(w * 0.92), int(w * 0.92 * 9 / 16)
    x0, y0 = (w - pw) // 2, int(h * 0.24)
    im.paste(Image.fromarray(cover(room, pw, ph)), (x0, y0))
    for i, (px, py) in enumerate(ROOM_PEOPLE):
        cx, cy = x0 + px * pw, y0 + py * ph
        if i == YOU:
            d.ellipse((cx - 26, cy - 26, cx + 26, cy + 26), outline=(37, 99, 235), width=6)
            d.text((cx, cy - 44), "you", font=font("segoeuib.ttf", int(w * 0.05)), fill=(37, 99, 235), anchor="mm")
        d.ellipse((cx - 11, cy - 11, cx + 11, cy + 11), fill=(255, 196, 0), outline=(40, 40, 40), width=2)
    d.text((w / 2, y0 + ph + h * 0.06), "Dots = people the room", font=font("segoeui.ttf", int(w * 0.055)), fill=(60, 66, 80), anchor="mm")
    d.text((w / 2, y0 + ph + h * 0.1), "camera sees right now", font=font("segoeui.ttf", int(w * 0.055)), fill=(60, 66, 80), anchor="mm")
    for k in range(4):
        x, y = w / 2 - 90 + k * 60, h * 0.9
        col = (34, 197, 94) if k <= 2 else (200, 205, 215)
        d.ellipse((x - 14, y - 14, x + 14, y + 14), fill=col)
    return np.array(im)


def map_pin(w: int, h: int, seed: int) -> np.ndarray:
    """A street map with a location pin (for 'fake location')."""
    im = Image.new("RGB", (w, h), (232, 236, 226))
    d = ImageDraw.Draw(im)
    rng = np.random.default_rng(seed)
    for _ in range(9):
        if rng.random() < 0.5:
            y = rng.uniform(0, h)
            d.line((0, y, w, y + rng.uniform(-30, 30)), fill=(255, 255, 255), width=int(rng.integers(6, 14)))
        else:
            x = rng.uniform(0, w)
            d.line((x, 0, x + rng.uniform(-30, 30), h), fill=(255, 255, 255), width=int(rng.integers(6, 14)))
    d.rectangle((w * 0.55, h * 0.15, w * 0.85, h * 0.4), fill=(200, 222, 196))
    cx, cy = w * 0.45, h * 0.5
    d.ellipse((cx - 28, cy - 70, cx + 28, cy - 14), fill=(220, 40, 40))
    d.polygon([(cx - 24, cy - 34), (cx + 24, cy - 34), (cx, cy + 10)], fill=(220, 40, 40))
    d.ellipse((cx - 10, cy - 52, cx + 10, cy - 32), fill=(255, 255, 255))
    return np.array(im)
