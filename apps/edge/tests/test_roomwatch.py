from conftest import near, unit

from edge.decision import Thresholds
from edge.gallery import Gallery
from edge.gate import FaceDet
from edge.roomwatch import RoomWatcher

A, B, X = unit(1), unit(2), unit(99)
GALLERY = {"students": [{"id": "stu-a", "name_initials": "AA", "embeddings": [A.tolist()]},
                        {"id": "stu-b", "name_initials": "BB", "embeddings": [B.tolist()]}]}


def make() -> tuple[RoomWatcher, list[str], list[float]]:
    g = Gallery()
    g.load(GALLERY)
    seen: list[str] = []
    unknown: list[float] = []
    return RoomWatcher(g, Thresholds(), seen.append, unknown.append), seen, unknown


def face(emb, w: float = 80) -> FaceDet:  # noqa: ANN001
    return FaceDet((100, 100, 100 + w, 180), 0.9, emb)


def test_enrolled_student_reported_every_5_seconds() -> None:
    w, seen, unknown = make()
    for k in range(40):  # 80 s of frames
        w.update([face(near(A, 0.8, 100 + k))], k * 2.0)
    # confirmed at 8 s, then every 5 s (SEEN_EVERY_S); frames are 2 s apart, so at 8, 14, 20, ... 74 s
    assert seen == ["stu-a"] * 12 and unknown == []


def test_a_stranger_sitting_in_triggers_one_alert_and_glimpses_do_not() -> None:
    w, seen, unknown = make()
    w.update([face(X)], 0.0)  # one glimpse
    w.update([face(X)], 30.0)
    assert unknown == []
    for k in range(10):  # sits there for 10 s
        w.update([face(X)], 40.0 + k)
    assert len(unknown) == 1 and unknown[0] < 0.3
    for k in range(10):  # still there: no second alert within 2 minutes
        w.update([face(X)], 60.0 + k)
    assert len(unknown) == 1 and seen == []


def test_small_or_blurry_faces_are_ignored() -> None:
    w, seen, unknown = make()
    for k in range(10):
        w.update([face(X, w=30), FaceDet((0, 0, 90, 90), 0.9, None)], float(k))
    assert seen == [] and unknown == []


def test_a_broken_embedding_is_ignored() -> None:
    w, seen, unknown = make()
    w.update([face(near(A, 0.8, 1))], 0.0)  # seed 1 = A itself -> NaN vector
    assert seen == [] and unknown == []


def test_one_lucky_frame_is_not_room_evidence() -> None:
    w, seen, _ = make()
    w.update([face(near(A, 0.8, 21))], 0.0)  # a single matching frame
    w.update([face(near(A, 0.8, 22))], 1.0)  # two frames, 1 s apart: still too little
    assert seen == []
    w.update([face(near(A, 0.8, 23))], 9.0)  # third look, spread over 9 s: confirmed
    assert seen == ["stu-a"]


def test_two_faces_matching_one_student_in_a_frame_count_for_neither() -> None:
    w, seen, _ = make()
    for k in range(10):
        w.update([face(near(A, 0.8, 10 + k)), FaceDet((300, 100, 380, 180), 0.9, near(A, 0.8, 50 + k))], k * 2.0)
    assert seen == [] and w.conflicts == 10


def test_named_body_keeps_a_confirmed_student_seen_but_never_marks_anyone() -> None:
    w, seen, _ = make()
    w.bodies_seen({"stu-a"}, 0.0)  # body named a, but a was never confirmed by face: nothing
    assert seen == []
    for k, t in enumerate((0.0, 5.0, 10.0)):
        w.update([face(near(A, 0.8, 60 + k))], t)  # face-confirmed at t=10
    assert seen == ["stu-a"]
    w.bodies_seen({"stu-a"}, 12.0)  # face hidden, body still there: not yet 5 s
    w.bodies_seen({"stu-a"}, 16.0)  # 6 s later: still in the room
    assert seen == ["stu-a", "stu-a"]


def test_recent_lists_students_whose_face_matched_in_the_last_minute() -> None:
    w, _, _ = make()
    w.update([face(near(A, 0.8, 300))], 0.0)
    w.update([face(near(B, 0.8, 301))], 50.0)
    assert w.recent(55.0) == {"stu-a", "stu-b"}
    assert w.recent(70.0) == {"stu-b"}  # A's last match was 70 s ago
