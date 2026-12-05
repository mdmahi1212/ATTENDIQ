"""Final room check, run when the professor ends the class: ~30 s of the room camera, BOTH bodies and faces.

- people in the room = the median of the per-frame body counts in the seat area (one frame can miss or double-count
  someone; the median over ~150 frames does not), plus the highest count seen;
- who is there = faces recognised at least twice in the window + bodies the body tracker already knows by name
  (people looking down or turned away are still named from earlier in class);
- unknown faces = clear faces matching nobody in the class.
"""

from __future__ import annotations

import threading
from collections import Counter
from collections.abc import Callable, Iterable, Sequence
from typing import Any

import numpy as np

from edge.decision import Thresholds
from edge.gallery import Gallery
from edge.gate import FaceDet

WINDOW_S = 30.0
MIN_SIGHTINGS = 2


class FinalCheck:
    def __init__(self, gallery: Gallery, thr: Thresholds, report: Callable[[dict[str, Any]], None],
                 window_s: float = WINDOW_S) -> None:
        self.gallery, self.thr, self._report, self.window_s = gallery, thr, report, window_s
        self._lock = threading.Lock()
        self._start: float | None = None
        self._counts: list[int] = []
        self._faces: Counter[str] = Counter()
        self._bodies: set[str] = set()
        self._unknown = 0
        # Students whose face the room camera matched recently and who have not left since (set by __main__):
        # someone with their head down for the whole 30 s window is still in the room (demo 2026-12-05: Refat, face
        # matched 88 s before the check, no exit; the count said 3 with 4 seated).
        self.recent: Callable[[float], set[str]] | None = None

    @property
    def running(self) -> bool:
        return self._start is not None

    def start(self, t: float) -> None:
        with self._lock:
            self._start = t
            self._counts, self._faces, self._bodies, self._unknown = [], Counter(), set(), 0

    def bodies(self, seated: int, named: Iterable[str | None], t: float) -> None:
        """One room-camera frame: people counted in the seat area + names the body tracker knows."""
        with self._lock:
            if self._start is None:
                return
            self._counts.append(seated)
            self._bodies.update(n for n in named if n)
        self._maybe_finish(t)

    def faces(self, faces: Sequence[FaceDet], t: float) -> None:
        with self._lock:
            if self._start is None:
                return
            for f in faces:
                if f.embedding is None:
                    continue
                m = self.gallery.match(f.embedding)
                if m.student_id and m.score >= self.thr.accept and m.margin >= self.thr.margin:
                    self._faces[m.student_id] += 1
                elif m.score < 0.30:
                    self._unknown += 1
        self._maybe_finish(t)

    def _maybe_finish(self, t: float) -> None:
        with self._lock:
            if self._start is None or t - self._start < self.window_s:
                return
            result = self.result(t)
            self._start = None
        self._report(result)

    def result(self, t: float) -> dict[str, Any]:
        """Call with the lock held (or from tests)."""
        counts = self._counts or [0]
        by_face = {s for s, n in self._faces.items() if n >= MIN_SIGHTINGS}
        hint = self.recent(t) if self.recent is not None else set()
        named = by_face | self._bodies | hint
        return {
            "seen_by_face": sorted(by_face),  # edge-only: re-sent as ROOM_SEEN, never posted with the result
            # High end of the window, not the median: in a seated room a hidden person (behind someone, head down)
            # makes the count too LOW far more often than YOLO11x invents one (5-min demo 2026-11-29: 4 people, the
            # median said 3, and finalize rule G marked a student who was still there absent).
            # ... and never fewer than the different students recognised by face in the window (hidden bodies).
            "count": max(int(round(float(np.percentile(counts, 90)))), len(by_face | hint)),
            "count_max": max(max(counts), len(by_face | hint)),
            "students": sorted(named),
            "unknown_faces": min(self._unknown, 99),
            "window_s": round(t - (self._start if self._start is not None else t), 1),
            "frames": len(self._counts),
        }
