from edge.detector import faceless_bodies, head_crops
from edge.gate import FaceDet


def test_head_crop_is_the_top_of_the_body_widened_and_clipped() -> None:
    (x0, y0, x1, y1), = head_crops(1920, 1080, [(1000, 300, 1060, 460)])  # small back-row body, 60 x 160
    assert y0 < 300 < y1 <= 300 + 0.5 * 160 + 1  # starts a bit above the box, ends around the shoulders
    assert x0 < 1000 and x1 > 1060  # wider than the box (head can lean out)
    (x0, y0, x1, y1), = head_crops(1920, 1080, [(0, 0, 40, 120)])
    assert x0 == 0 and y0 == 0  # clipped to the picture


def test_tiny_boxes_are_skipped() -> None:
    assert head_crops(1920, 1080, [(10, 10, 18, 30)]) == []


def test_only_bodies_without_a_face_in_their_head_area_are_zoomed() -> None:
    seated_front = (100, 200, 300, 700)
    back_row = (900, 250, 960, 420)
    face_front = FaceDet((170, 220, 230, 290), 0.9, None)
    assert faceless_bodies([seated_front, back_row], [face_front]) == [back_row]
    assert faceless_bodies([seated_front], [FaceDet((170, 600, 230, 660), 0.9, None)]) == [seated_front]  # hand, not head
