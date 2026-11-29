from edge.reentry import ReentryConfirm


def make() -> tuple[ReentryConfirm, list[str]]:
    out: list[str] = []
    return ReentryConfirm(out.append), out


def test_door_face_then_one_more_in_the_room_confirms_the_return() -> None:
    r, out = make()
    r.room_count(3, 0.0)
    r.door_reentry("jidan", 10.0)
    r.room_count(3, 20.0)
    assert out == []
    r.room_count(4, 40.0)
    assert out == ["jidan"]


def test_looking_in_at_the_door_without_coming_in_is_not_a_return() -> None:
    r, out = make()
    r.room_count(3, 0.0)
    r.door_reentry("jidan", 10.0)
    for t in range(20, 200, 10):
        r.room_count(3, float(t))
    r.room_count(4, 205.0)  # someone else, long after: too late
    assert out == []


def test_two_returns_need_the_count_to_rise_by_two() -> None:
    r, out = make()
    r.room_count(2, 0.0)
    r.door_reentry("a", 5.0)
    r.door_reentry("b", 6.0)
    r.room_count(3, 20.0)
    assert out == ["a"]
    r.room_count(4, 30.0)
    assert out == ["a", "b"]
