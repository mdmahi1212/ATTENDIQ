"""Coming back after leaving: a door face alone is not proof (someone can look in at the door and walk away again,
user report 2026-11-24), but a door face FOLLOWED BY one more person in the room is.

The gate reports each re-entry (a recognised face after that student's OUT). When the room camera's stable count
rises above what it was at that moment within WINDOW_S, the student is confirmed back: the edge sends ROOM_SEEN
{via: 'reentry_count'}, which finalize accepts as "seen in the room after the last OUT". One rise confirms one
re-entry (oldest first), so two people coming back need the count to rise by two.
"""

from __future__ import annotations

import threading
from collections.abc import Callable

WINDOW_S = 90.0


class ReentryConfirm:
    def __init__(self, confirm: Callable[[str], None], window_s: float = WINDOW_S) -> None:
        self._confirm, self.window_s = confirm, window_s
        self._count: int | None = None
        self._pending: list[tuple[float, str, int]] = []  # (time, student, room count at that time)
        self._lock = threading.Lock()

    def reset(self) -> None:
        with self._lock:
            self._count = None
            self._pending.clear()

    def door_reentry(self, sid: str, t: float) -> None:
        with self._lock:
            if self._count is not None:
                self._pending = [p for p in self._pending if p[1] != sid]
                self._pending.append((t, sid, self._count))

    def room_count(self, count: int, t: float) -> None:
        done: list[str] = []
        with self._lock:
            self._count = count
            self._pending = [p for p in self._pending if t - p[0] <= self.window_s]
            self._pending.sort()
            used = 0
            keep = []
            for p in self._pending:
                if count >= p[2] + used + 1:
                    used += 1
                    done.append(p[1])
                else:
                    keep.append(p)
            self._pending = keep
        for sid in done:
            self._confirm(sid)
