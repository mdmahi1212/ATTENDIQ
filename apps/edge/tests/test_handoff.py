import numpy as np
from conftest import near, unit

from edge.handoff import AppearanceHandoff

A, B = unit(71), unit(72)


def fake(vectors: dict[int, np.ndarray]):  # noqa: ANN201
    """Embedder that reads the 'person' from the crop's first pixel (test frames are painted per person)."""
    return lambda crops: [vectors[int(c[0, 0, 0])] for c in crops]


def frame_of(person: int) -> np.ndarray:
    return np.full((400, 400, 3), person, np.uint8)


BOX = (10.0, 10.0, 200.0, 390.0)


def test_room_body_named_only_on_a_clear_match_among_door_students() -> None:
    h = AppearanceHandoff(fake({1: A, 2: B, 3: near(A, 0.9, 73), 4: near(A, 0.6, 74)}))
    h.door_seen("a", frame_of(1), BOX)
    h.door_seen("b", frame_of(2), BOX)
    assert h.match(frame_of(3), BOX, exclude=set())[0] == "a"  # looks like a at the door
    assert h.match(frame_of(3), BOX, exclude={"a"})[0] is None  # a is already named in the room: not a candidate
    assert h.match(frame_of(4), BOX, exclude=set())[0] is None  # weak resemblance: stays unnamed


def test_two_door_students_dressed_alike_give_no_name() -> None:
    twin = near(A, 0.95, 75)
    h = AppearanceHandoff(fake({1: A, 2: twin, 3: near(A, 0.92, 76)}))
    h.door_seen("a", frame_of(1), BOX)
    h.door_seen("b", frame_of(2), BOX)
    assert h.match(frame_of(3), BOX, exclude=set())[0] is None  # best and runner-up too close


def test_tiny_boxes_are_ignored_and_reset_forgets() -> None:
    h = AppearanceHandoff(fake({1: A}))
    h.door_seen("a", frame_of(1), (0, 0, 10, 10))
    assert h.wants("a")
    h.door_seen("a", frame_of(1), BOX)
    h.reset()
    assert h.match(frame_of(1), BOX, exclude=set())[0] is None
