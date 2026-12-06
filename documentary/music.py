"""Original ambient documentary score: slow minor pads, a soft pulse and a gentle lift at the end (synthesised, no samples)."""
import sys
import wave

import numpy as np

SR = 44100
DUR = float(sys.argv[1]) if len(sys.argv) > 1 else 180.0
OUT = sys.argv[2] if len(sys.argv) > 2 else "music.wav"
n = int(SR * DUR)
t = np.arange(n) / SR
rng = np.random.default_rng(7)


def note(f: float) -> float:
    return 440.0 * 2 ** ((f - 69) / 12)


# A minor -> F -> C -> G, 8 s per chord
CHORDS = [[57, 60, 64, 69], [53, 57, 60, 65], [48, 55, 60, 64], [55, 59, 62, 67]]
CH = 8.0
pad = np.zeros(n)
for k in range(int(DUR / CH) + 1):
    s, e = int(k * CH * SR), min(n, int((k + 1) * CH * SR + 2.5 * SR))
    if s >= n:
        break
    tt = t[s:e] - k * CH
    env = np.minimum(1, tt / 2.5) * np.clip((CH + 2.5 - tt) / 2.5, 0, 1)
    for m in CHORDS[k % 4]:
        for det in (-0.07, 0.0, 0.07):  # chorus
            f = note(m) * 2 ** (det / 12)
            ph = rng.uniform(0, 6.28)
            pad[s:e] += env * (np.sin(2 * np.pi * f * tt + ph) + 0.25 * np.sin(4 * np.pi * f * tt + ph)) / 12
    # low bass on the root
    root = CHORDS[k % 4][0] - 12
    pad[s:e] += env * 0.35 * np.sin(2 * np.pi * note(root) * tt)

# soft pulse (like a slow heartbeat) from 10 s, every 1 s, stronger toward the end
pulse = np.zeros(n)
for b in np.arange(10.0, DUR - 6, 1.0):
    i = int(b * SR)
    m = min(n - i, int(0.35 * SR))
    tt = np.arange(m) / SR
    amp = 0.25 + 0.35 * (b / DUR)
    pulse[i:i + m] += amp * np.sin(2 * np.pi * 55 * tt) * np.exp(-tt * 14)

# airy shimmer: high notes of the chord, slow tremolo
sh = np.zeros(n)
for k in range(int(DUR / CH) + 1):
    s, e = int(k * CH * SR), min(n, int((k + 1) * CH * SR))
    if s >= n:
        break
    tt = t[s:e] - k * CH
    f = note(CHORDS[k % 4][-1] + 12)
    sh[s:e] += 0.05 * np.sin(2 * np.pi * f * tt) * (0.5 + 0.5 * np.sin(2 * np.pi * 0.25 * tt))

mix = pad + pulse + sh
# simple reverb: a few decaying echoes
out = mix.copy()
for d, g in ((0.113, 0.35), (0.271, 0.25), (0.419, 0.18), (0.683, 0.12)):
    k = int(d * SR)
    out[k:] += g * mix[:-k]
# fade in / out
fi, fo = int(3 * SR), int(5 * SR)
out[:fi] *= np.linspace(0, 1, fi)
out[-fo:] *= np.linspace(1, 0, fo)
out /= np.max(np.abs(out)) + 1e-9
out *= 0.8
st = np.stack([out, np.roll(out, int(0.012 * SR))], axis=1)  # slight stereo width
with wave.open(OUT, "wb") as w:
    w.setnchannels(2)
    w.setsampwidth(2)
    w.setframerate(SR)
    w.writeframes((st * 32767).astype(np.int16).tobytes())
print("music", DUR, "s ->", OUT)
