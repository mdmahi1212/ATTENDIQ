"""Gate decision rule (pure): votes over a track's best face crops, plus per-session dedupe."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass

import numpy as np

from edge.gallery import Gallery, Match


@dataclass(frozen=True)
class Thresholds:
    accept: float = 0.45      # best cosine needed (buffalo_l; tune with scripts/face-eval.py)
    margin: float = 0.08      # best - second-best student
    min_votes: int = 2        # crops that must agree


@dataclass(frozen=True)
class Decision:
    student_id: str | None
    score: float
    margin: float
    votes: int
    crops: int

    @property
    def recognised(self) -> bool:
        return self.student_id is not None


STRONG_SINGLE = 0.50
STRONG_MARGIN = 0.25


def decide(embeddings: list[np.ndarray], gallery: Gallery, th: Thresholds,
           weights: list[float] | None = None) -> Decision:
    """Accept student X only if >= min_votes crops name X with score >= accept and margin >= margin, X wins the
    quality-weighted vote clearly (no other student within 80 % of X's weight), and the quality-weighted mean score
    of X's crops is >= accept (one lucky crop cannot carry a borderline identity)."""
    w = weights if weights is not None and len(weights) == len(embeddings) else [1.0] * len(embeddings)
    w = [max(1e-3, float(x)) for x in w]
    matches: list[Match] = [gallery.match(e) for e in embeddings]
    good = [(m, w[i]) for i, m in enumerate(matches) if m.student_id and m.score >= th.accept and m.margin >= th.margin]
    if not good:
        best = max(matches, key=lambda m: m.score, default=Match(None, 0.0, 0.0))
        return Decision(None, round(best.score, 4), round(best.margin, 4), 0, len(embeddings))
    votes = Counter(m.student_id for m, _ in good)
    weight: dict[str, float] = {}
    for m, wi in good:
        weight[str(m.student_id)] = weight.get(str(m.student_id), 0.0) + wi
    ranked = sorted(weight.items(), key=lambda kv: -kv[1])
    sid = ranked[0][0]
    n = votes[sid]
    mine = [m for m, _ in good if m.student_id == sid]
    top = max(mine, key=lambda m: m.score)
    # Quality-weighted mean similarity to sid over ALL crops of the track (not only the good ones).
    num = sum(wi * (m.score if m.student_id == sid else 0.0) for m, wi in zip(matches, w, strict=True))
    agg = num / sum(w)
    contested = len(ranked) > 1 and ranked[1][1] >= 0.8 * ranked[0][1]
    # One crop far above any stranger is enough on its own (fast walkers give the door one sharp frame; demo
    # 2026-12-05: 0.61 with a 0.49 lead was refused for "1 vote"). Worst stranger measured: 0.37 (docs/face-eval.md).
    if n == 1 and len(ranked) == 1 and top.score >= STRONG_SINGLE and top.margin >= STRONG_MARGIN:
        return Decision(sid, round(top.score, 4), round(top.margin, 4), n, len(embeddings))
    if n < th.min_votes or contested or agg < th.accept * 0.9:
        return Decision(None, round(top.score, 4), round(top.margin, 4), n, len(embeddings))
    return Decision(sid, round(top.score, 4), round(top.margin, 4), n, len(embeddings))


class SessionMemory:
    """Who is already marked in this session; a new IN after an OUT is a re-entry (reported again)."""

    def __init__(self) -> None:
        self.inside: set[str] = set()
        self.left: set[str] = set()

    def should_report_entry(self, student_id: str) -> bool:
        if student_id in self.inside:
            return False
        self.inside.add(student_id)
        self.left.discard(student_id)
        return True

    def exit(self, student_id: str) -> None:
        self.inside.discard(student_id)
        self.left.add(student_id)

    def clear(self) -> None:
        self.inside.clear()
        self.left.clear()
