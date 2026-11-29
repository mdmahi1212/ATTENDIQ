"""Session gallery in RAM: students enrolled in the section with an ACTIVE face profile. Wiped on stop."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any

import numpy as np


@dataclass(frozen=True)
class Match:
    student_id: str | None
    score: float
    second: float  # best score of a DIFFERENT student

    @property
    def margin(self) -> float:
        return self.score - self.second


DIM = 512
# glintr100 scores everyone ~0.05 higher than buffalo_l (strangers too: worst impostor 0.369 vs 0.319 on the same
# 6654 pairs, docs/face-eval.md). Shifting v2 down puts both models on one scale, so one accept threshold (0.40)
# keeps the same safety margin above the worst stranger for both.
V2_OFFSET = 0.05


def _unit_rows(vs: list[Any]) -> list[np.ndarray]:
    out = []
    for e in vs or []:
        v = np.asarray(e, dtype=np.float32)
        n = float(np.linalg.norm(v))
        if v.shape == (DIM,) and n > 0 and np.isfinite(v).all():
            out.append(v / n)
    return out


class Gallery:
    """Two recognition models: buffalo_l (v1, every student) and antelopev2 glintr100 (v2, students who enrolled
    with it). A live face embedding is either 512-d (v1 only) or 1024-d = v1 ++ v2 (edge.detector with the v2 model).
    Each student is scored with v2 when both sides have it (more accurate), else with v1."""

    def __init__(self) -> None:
        self._m = np.zeros((0, DIM), dtype=np.float32)
        self._owner: list[str] = []
        self._m2 = np.zeros((0, DIM), dtype=np.float32)
        self._owner2: list[str] = []
        self.students: dict[str, str] = {}  # id -> initials

    def __len__(self) -> int:
        return len(self.students)

    @property
    def v2_students(self) -> set[str]:
        return set(self._owner2)

    def load(self, data: dict[str, Any]) -> None:
        rows: list[np.ndarray] = []
        owners: list[str] = []
        rows2: list[np.ndarray] = []
        owners2: list[str] = []
        students: dict[str, str] = {}
        for s in data.get("students", []):
            sid = str(s["id"])
            students[sid] = str(s.get("name_initials") or "")
            for v in _unit_rows(s.get("embeddings")):
                rows.append(v)
                owners.append(sid)
            for v in _unit_rows(s.get("embeddings_v2")):
                rows2.append(v)
                owners2.append(sid)
        self._m = np.vstack(rows) if rows else np.zeros((0, DIM), dtype=np.float32)
        self._owner = owners
        self._m2 = np.vstack(rows2) if rows2 else np.zeros((0, DIM), dtype=np.float32)
        self._owner2 = owners2
        self.students = students

    def clear(self) -> None:
        self._m = np.zeros((0, DIM), dtype=np.float32)
        self._owner = []
        self._m2 = np.zeros((0, DIM), dtype=np.float32)
        self._owner2 = []
        self.students = {}

    @staticmethod
    def _best(m: np.ndarray, owners: list[str], v: np.ndarray) -> dict[str, float]:
        best: dict[str, float] = {}
        if not owners:
            return best
        for owner, sc in zip(owners, (m @ v).tolist(), strict=True):
            if sc > best.get(owner, -1.0):
                best[owner] = sc
        return best

    def match(self, emb: np.ndarray) -> Match:
        """Cosine = matrix @ unit vector; per student the max over their embeddings (v2 where available)."""
        if not self._owner:
            return Match(None, 0.0, 0.0)
        e = emb.astype(np.float32).ravel()
        if not np.isfinite(e).all() or e.shape[0] not in (DIM, 2 * DIM):  # a broken crop must never crash the loop
            return Match(None, 0.0, 0.0)
        v1 = e[:DIM] / (float(np.linalg.norm(e[:DIM])) or 1.0)
        best = self._best(self._m, self._owner, v1)
        if e.shape[0] == 2 * DIM and self._owner2:
            v2 = e[DIM:] / (float(np.linalg.norm(e[DIM:])) or 1.0)
            v2_best = self._best(self._m2, self._owner2, v2)
            best.update({k: sc - V2_OFFSET for k, sc in v2_best.items()})  # v2 replaces v1 where enrolled
        ranked = sorted(best.items(), key=lambda kv: -kv[1])
        second = ranked[1][1] if len(ranked) > 1 else 0.0
        return Match(ranked[0][0], float(ranked[0][1]), float(second))
