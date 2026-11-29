"""Door -> room identity handoff by body appearance (no face needed in the room).

The door camera recognises a student's FACE as they walk in; at that moment the body box around that face is
described with an appearance vector (YOLO11x backbone features of the body crop, the same kind of features BoT-SORT
uses). In the room, a body that has carried no face-based name for a while is compared ONLY with students the door
recognised this session who are not already named in the room. A clear, unambiguous match names that body.

The name is used for one thing: who left, if that body walks out (edge.bodyexit). It never marks anyone present and
never keeps anyone 'seen' (edge.roomwatch only pings students its face rule confirmed). Clothing can be shared, so the
match must be strong AND well ahead of the runner-up; otherwise the body stays unnamed (the room count still drops).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable, Iterable

import numpy as np

log = logging.getLogger("edge.handoff")

Box = tuple[float, float, float, float]
Embedder = Callable[[list[np.ndarray]], list[np.ndarray]]


def crop(frame: np.ndarray, box: Box) -> np.ndarray | None:
    h, w = frame.shape[:2]
    x1, y1, x2, y2 = (int(max(0, min(v, lim))) for v, lim in zip(box, (w, h, w, h), strict=True))
    if x2 - x1 < 24 or y2 - y1 < 48:
        return None
    return frame[y1:y2, x1:x2]


def yolo_embedder(weights: str, device: str) -> Embedder:
    """A SEPARATE YOLO instance (embedding with the tracking model would reset BoT-SORT's state)."""
    from ultralytics import YOLO

    from edge.occupancy import resolve_device

    model = YOLO(weights)
    device = resolve_device(device)  # ultralytics rejects "auto"

    def embed(crops: list[np.ndarray]) -> list[np.ndarray]:
        feats = model.embed(crops, device=device, verbose=False)
        out = []
        for f in feats:
            v = f.detach().float().cpu().numpy().ravel()
            out.append(v / (float(np.linalg.norm(v)) or 1.0))
        return out

    return embed


class AppearanceHandoff:
    def __init__(self, embed: Embedder, accept: float = 0.80, margin: float = 0.10, per_student: int = 4) -> None:
        self._embed, self.accept, self.margin, self.per_student = embed, accept, margin, per_student
        self._door: dict[str, list[np.ndarray]] = {}
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._door.clear()

    def wants(self, sid: str) -> bool:
        with self._lock:
            return len(self._door.get(sid, [])) < self.per_student

    def door_seen(self, sid: str, frame: np.ndarray, box: Box) -> None:
        c = crop(frame, box)
        if c is None:
            return
        v = self._embed([c])[0]
        with self._lock:
            self._door.setdefault(sid, []).append(v)

    def match(self, frame: np.ndarray, box: Box, exclude: Iterable[str]) -> tuple[str | None, float, float]:
        """(student or None, best similarity, runner-up) among door-recognised students not in `exclude`."""
        c = crop(frame, box)
        with self._lock:
            cands = {s: np.vstack(v) for s, v in self._door.items() if v and s not in set(exclude)}
        if c is None or not cands:
            return None, 0.0, 0.0
        v = self._embed([c])[0]
        scores = sorted(((float((m @ v).max()), s) for s, m in cands.items()), reverse=True)
        best, sid = scores[0]
        second = scores[1][0] if len(scores) > 1 else 0.0
        ok = best >= self.accept and best - second >= self.margin
        log.debug("handoff candidate: best %.3f runner-up %.3f -> %s", best, second, sid if ok else "no name")
        return (sid if ok else None), best, second
