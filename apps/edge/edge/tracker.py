"""Small IoU tracker for face boxes: one walk through the door = one track_id (ByteTrack-style greedy matching)."""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np

from edge.geometry import Box, Point, centre, iou


@dataclass
class Track:
    track_id: int
    box: Box
    first_seen: float
    last_seen: float
    history: list[Point] = field(default_factory=list)
    embeddings: list[tuple[float, np.ndarray]] = field(default_factory=list)  # (quality, unit vector)
    direction: str | None = None   # set once when it crosses the entry line
    decided: bool = False
    student_id: str | None = None
    missed: int = 0
    key: int | None = None  # body track id (door camera): faces on one body are one walk-in

    def add_embedding(self, quality: float, emb: np.ndarray, keep: int) -> None:
        self.embeddings.append((quality, emb))
        self.embeddings.sort(key=lambda x: -x[0])
        del self.embeddings[keep:]


class IouTracker:
    def __init__(self, iou_min: float = 0.25, max_missed: int = 8, keep_embeddings: int = 5,
                 near: float = 0.0) -> None:
        self.iou_min = iou_min
        # near > 0: a detection that misses the IoU test still continues a track when its centre is within
        # near x the face width and the size changed less than 2.5x. A face walking up to the door camera grows
        # and moves faster than box overlap allows at a few processed frames per second (one walk-in was split
        # into ten 1-frame tracks at ~5 fps, so it never counted as IN).
        self.near = near
        self.max_missed = max_missed
        self.keep = keep_embeddings
        self.tracks: dict[int, Track] = {}
        self._next = 1

    def update(self, dets: list[tuple[Box, float, np.ndarray | None]], t: float,
               keys: list[int | None] | None = None) -> tuple[list[Track], list[Track]]:
        """dets = (box, quality, embedding|None); keys = optional body track id per det (same body = same track,
        different bodies are never joined by proximity). Returns (tracks touched this frame, tracks that ended)."""
        ks = keys if keys is not None and len(keys) == len(dets) else [None] * len(dets)
        pairs = sorted(((self._keyed(tr, ks[i], d[0]), tid, i) for tid, tr in self.tracks.items()
                        for i, d in enumerate(dets)), reverse=True)
        used_t: set[int] = set()
        used_d: set[int] = set()
        touched: list[Track] = []
        for score, tid, i in pairs:
            if score <= 0 or tid in used_t or i in used_d:
                continue
            used_t.add(tid)
            used_d.add(i)
            touched.append(self._apply(self.tracks[tid], dets[i], t, ks[i]))
        for i, d in enumerate(dets):
            if i not in used_d:
                tr = Track(self._next, d[0], t, t, key=ks[i])
                self._next += 1
                self.tracks[tr.track_id] = tr
                touched.append(self._apply(tr, d, t, ks[i]))
        ended: list[Track] = []
        for tid in list(self.tracks):
            if tid not in used_t and all(tr.track_id != tid for tr in touched):
                tr = self.tracks[tid]
                tr.missed += 1
                if tr.missed > self.max_missed:
                    ended.append(self.tracks.pop(tid))
        return touched, ended

    def _keyed(self, tr: Track, key: int | None, box: Box) -> float:
        if key is not None and tr.key is not None:
            if key == tr.key:
                return 3.0  # same body track: always the same person
            o = iou(tr.box, box)
            return 1.0 + o if o >= self.iou_min else 0.0  # different bodies: only a real overlap joins them
        return self._score(tr.box, box)

    def _score(self, a: Box, b: Box) -> float:
        """> 1: IoU match (IoU + 1, always preferred); 0..1: proximity match; 0: no match."""
        o = iou(a, b)
        if o >= self.iou_min:
            return 1.0 + o
        if self.near <= 0:
            return 0.0
        wa, wb = a[2] - a[0], b[2] - b[0]
        if wa <= 0 or wb <= 0 or not 0.4 <= wb / wa <= 2.5:
            return 0.0
        (ax, ay), (bx, by) = centre(a), centre(b)
        dist = ((ax - bx) ** 2 + (ay - by) ** 2) ** 0.5
        return max(0.0, 1.0 - dist / (self.near * max(wa, wb)))

    def _apply(self, tr: Track, det: tuple[Box, float, np.ndarray | None], t: float,
               key: int | None = None) -> Track:
        tr.box, tr.last_seen, tr.missed = det[0], t, 0
        if key is not None:
            tr.key = key
        tr.history.append(centre(det[0]))
        del tr.history[:-60]
        if det[2] is not None:
            tr.add_embedding(det[1], det[2], self.keep)
        return tr

    def clear(self) -> list[Track]:
        ended = list(self.tracks.values())
        self.tracks.clear()
        return ended


class IdTracker:
    """Same interface as IouTracker, but the ids come from an external tracker (BoT-SORT + ReID in YOLO).
    Detections without an id are ignored; a track ends when its id is not seen for max_missed updates."""

    def __init__(self, max_missed: int = 8) -> None:
        self.max_missed = max_missed
        self.tracks: dict[int, Track] = {}

    def update(self, dets: list[tuple[Box, int | None]], t: float) -> tuple[list[Track], list[Track]]:
        touched: list[Track] = []
        for box, tid in dets:
            if tid is None:
                continue
            tr = self.tracks.get(tid)
            if tr is None:
                tr = self.tracks[tid] = Track(tid, box, t, t)
            tr.box, tr.last_seen, tr.missed = box, t, 0
            tr.history.append(centre(box))
            del tr.history[:-60]
            touched.append(tr)
        seen = {tr.track_id for tr in touched}
        ended: list[Track] = []
        for tid in list(self.tracks):
            if tid not in seen:
                self.tracks[tid].missed += 1
                if self.tracks[tid].missed > self.max_missed:
                    ended.append(self.tracks.pop(tid))
        return touched, ended

    def clear(self) -> list[Track]:
        ended = list(self.tracks.values())
        self.tracks.clear()
        return ended
