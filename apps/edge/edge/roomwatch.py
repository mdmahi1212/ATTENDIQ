"""Room camera face report (rules B, C, E): who the room camera actually sees during class.

- ROOM_SEEN {student_id}: an enrolled student's face recognised in the room, at most once a minute per student.
  Confirmed only after CONFIRM_HITS matching frames spread over >= CONFIRM_SPAN_S (several independent looks, not
  one lucky frame), and never when two faces in the same frame match the same student (identity conflict).
  At the end the database flags door-marked or self-verified students never seen in the room as 'unconfirmed'.
- ROOM_UNKNOWN_FACE {score}: a clear face that matches nobody in this class, seen in several frames, at most once
  every 2 minutes (a stand-in sitting in for someone?). The professor is alerted. No picture or embedding is sent.
"""

from __future__ import annotations

from collections import deque
from collections.abc import Callable, Sequence

from edge.decision import Thresholds
from edge.gallery import Gallery
from edge.gate import FaceDet

SEEN_EVERY_S = 30.0  # was 60: finalize judges 'still here' from the last ROOM_SEEN; report presence twice a minute
UNKNOWN_EVERY_S = 120.0
UNKNOWN_FRAMES = 5  # frames with an unknown clear face ...
UNKNOWN_WINDOW_S = 10.0  # ... within this many seconds
UNKNOWN_BELOW = 0.30  # best match clearly below the accept threshold (not a borderline enrolled student)
CONFIRM_HITS = 3          # matching frames needed ...
CONFIRM_SPAN_S = 8.0      # ... spread over at least this long ...
CONFIRM_WINDOW_S = 120.0  # ... within this window


class RoomWatcher:
    def __init__(self, gallery: Gallery, thr: Thresholds, seen: Callable[[str], None],
                 unknown: Callable[[float], None], min_face_px: int = 50,
                 seen_body: Callable[[str], None] | None = None) -> None:
        self.gallery, self.thr, self._seen, self._unknown = gallery, thr, seen, unknown
        self.min_face_px = min_face_px
        self._seen_body = seen_body or seen
        self._last_seen: dict[str, float] = {}
        self.last_face: dict[str, float] = {}  # student -> last time their face matched in the room (any frame)
        self._hits: dict[str, deque[float]] = {}
        self.conflicts = 0
        self._unknown_frames: deque[float] = deque()
        self._last_unknown = -1e9

    def reset(self) -> None:
        self._last_seen.clear()
        self.last_face.clear()
        self._hits.clear()
        self.conflicts = 0
        self._unknown_frames.clear()
        self._last_unknown = -1e9

    def recent(self, t: float, window_s: float = 60.0) -> set[str]:
        """Different students whose face matched in the room in the last window_s (each one is a real person here)."""
        return {sid for sid, q in self._hits.items() if q and t - q[-1] <= window_s}

    def bodies_seen(self, students: set[str], t: float) -> None:
        """Named bodies in view (face seen earlier in this body, BoT-SORT keeps the id): a student whose face is hidden
        or turned away is still in the room. Only for students the face rule already confirmed, at most once a
        minute: this keeps them 'seen' for the leaving rule (finalize rule G) but never marks anyone by body alone."""
        for sid in students:
            last = self._last_seen.get(sid)
            if last is not None and t - last >= SEEN_EVERY_S:
                self._last_seen[sid] = t
                self._seen_body(sid)

    def confirm(self, sid: str, t: float) -> bool:
        """Record one matching frame for sid; True once it has CONFIRM_HITS hits spread over CONFIRM_SPAN_S."""
        q = self._hits.setdefault(sid, deque())
        q.append(t)
        while q and t - q[0] > CONFIRM_WINDOW_S:
            q.popleft()
        return len(q) >= CONFIRM_HITS and q[-1] - q[0] >= CONFIRM_SPAN_S

    def update(self, faces: Sequence[FaceDet], t: float) -> None:
        if len(self.gallery) == 0:
            return
        unknown_best: float | None = None
        named: dict[str, int] = {}
        for f in faces:
            if f.embedding is None or f.box[2] - f.box[0] < self.min_face_px:
                continue
            m = self.gallery.match(f.embedding)
            if m.student_id and m.score >= self.thr.accept and m.margin >= self.thr.margin:
                named[m.student_id] = named.get(m.student_id, 0) + 1
            elif m.score < UNKNOWN_BELOW:
                unknown_best = m.score if unknown_best is None else max(unknown_best, m.score)
        for sid, n in named.items():
            if n == 1:
                self.last_face[sid] = t
            if n > 1:  # two people look like the same student: trust neither in this frame
                self.conflicts += 1
                continue
            if self.confirm(sid, t) and t - self._last_seen.get(sid, -1e9) >= SEEN_EVERY_S:
                self._last_seen[sid] = t
                self._seen(sid)
        if unknown_best is None:
            return
        self._unknown_frames.append(t)
        while self._unknown_frames and t - self._unknown_frames[0] > UNKNOWN_WINDOW_S:
            self._unknown_frames.popleft()
        if len(self._unknown_frames) >= UNKNOWN_FRAMES and t - self._last_unknown >= UNKNOWN_EVERY_S:
            self._last_unknown = t
            self._unknown_frames.clear()
            self._unknown(round(unknown_best, 3))
