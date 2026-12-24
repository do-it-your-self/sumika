import numpy as np
import pycolmap
import pytest

from scan_processing.scene.photo_measure import View
from scan_processing.scene.remeasure import Outline, Remeasured, remeasure
from tests.camera_models import look_from, make_model

LENS = pycolmap.Camera(model="PINHOLE", width=800, height=600, params=[500, 500, 400, 300])
# ブラウザーの座標。カメラは高さ 1.6 m から、3 m 先の壁を見る
CENTERS = {"a.jpg": (0, 1.6, 0), "b.jpg": (0.5, 1.6, 0)}
MODEL = make_model(
    {name: look_from(np.multiply(center, (1, -1, -1))) for name, center in CENTERS.items()}, LENS
)
WINDOW = (-0.6, 0.8, 1.0, 2.1)
"""左、右、下、上。"""


def outline(name: str, place: tuple[float, ...], *, boxed: bool = False) -> Outline:
    """壁の place にある窓が、写真に写った形。boxed なら、切り抜きは左半分だけで、枠は全体。"""
    image = MODEL.find_image_with_name(name)
    x, y, _ = CENTERS[name]
    left, right, bottom, top = place
    columns = [round(400 + 500 * (edge - x) / 3) for edge in (left, right)]
    rows = [round(300 - 500 * (edge - y) / 3) for edge in (top, bottom)]
    mask = np.zeros((600, 800), bool)
    mask[max(rows[0], 0) : rows[1], max(columns[0], 0) : columns[1]] = True
    view = View(image, MODEL.camera(1))
    if not boxed:
        return Outline(view, mask)
    mask[:, sum(columns) // 2 :] = False
    return Outline(view, mask, (columns[0], rows[0], columns[1], rows[1]))


def wall_around(place: tuple[float, ...], z: float = -3) -> np.ndarray:
    """窓の所だけ抜けた壁の粒。"""
    chance = np.random.default_rng(0)
    points = chance.uniform([-3, 0, z - 0.01], [3, 2.6, z + 0.01], (40000, 3))
    left, right, bottom, top = place
    x, y, _ = points.T
    return points[~((x > left) & (x < right) & (y > bottom) & (y < top))]


def glass(place: tuple[float, ...], z: float = -3) -> np.ndarray:
    """窓の左下だけにある粒。"""
    left, right, bottom, top = place
    corner = [(left + right) / 2, (bottom + top) / 2, z + 0.02]
    return np.random.default_rng(1).uniform([left, bottom, z - 0.02], corner, (500, 3))


def measure(
    *outlines: Outline, kind: str = "window", place: tuple = WINDOW, floor_m: float | None = 0
) -> Remeasured | None:
    return remeasure(kind, outlines, wall_around(place), glass(place), floor_m)


def test_measures_the_whole_window_from_two_photos() -> None:
    found = measure(outline("a.jpg", WINDOW), outline("b.jpg", WINDOW))
    assert found.extent.width_m == pytest.approx(1.4, abs=0.03)
    assert (found.extent.bottom_m, found.extent.top_m) == pytest.approx((1.0, 2.1), abs=0.02)
    assert (found.photos, found.is_cut_off, found.is_usual) == ((0, 1), False, True)
    assert found.softness_m == 0.02


def test_a_box_is_used_for_a_mask_that_is_not_whole() -> None:
    found = measure(outline("a.jpg", WINDOW, boxed=True))
    assert found.extent.width_m == pytest.approx(1.4, abs=0.02)
    assert found.extent.height_m == pytest.approx(1.1, abs=0.02)


def test_the_softness_is_half_the_difference_of_the_photos() -> None:
    wider = (-0.6, 1.0, 1.0, 2.1)
    found = measure(outline("a.jpg", WINDOW), outline("b.jpg", wider))
    assert found.extent.width_m == pytest.approx(1.5, abs=0.03)
    assert found.softness_m == pytest.approx(0.1, abs=0.01)


def test_a_photo_that_cuts_the_window_off_is_used_only_when_there_is_no_other() -> None:
    wide = (-2.2, 1.75, 1.0, 2.1)
    # a.jpg には左右とも入るが、右へ寄った b.jpg では、左が切れる
    cut_off = outline("b.jpg", wide)
    both = measure(outline("a.jpg", wide), cut_off, place=wide)
    assert (both.photos, both.is_cut_off) == ((0,), False)
    alone = measure(cut_off, place=wide)
    assert (alone.photos, alone.is_cut_off) == ((0,), True)
    assert alone.extent.width_m == pytest.approx(1.75 + 1.9, abs=0.06)


def test_a_door_below_the_floor_is_put_on_it() -> None:
    """壁が見つからず、面が実際より遠いと、ドアは床の下まで伸びる。"""
    door = (-0.45, 0.45, 0.0, 2.0)
    far = glass(door, z=-3.6)
    outlines = [outline("a.jpg", door)]
    sunken = remeasure("window", outlines, far, far, 0)
    assert sunken.extent.bottom_m == pytest.approx(-0.32, abs=0.03)
    assert not sunken.is_usual
    standing = remeasure("door", outlines, far, far, 0)
    assert standing.extent.bottom_m == 0
    assert standing.extent.width_m == pytest.approx(0.9, abs=0.02)
    assert standing.extent.top_m == pytest.approx(2.0, abs=0.03)
    assert standing.is_usual
    assert not remeasure("door", outlines, far, far, None).extent.bottom_m == 0


@pytest.mark.parametrize(
    ("kind", "place", "is_usual"),
    [
        ("door", (-0.45, 0.45, 0.4, 2.4), True),
        ("door", (-0.45, 0.45, 1.0, 2.3), False),
        ("door", (-0.2, 0.2, 0.4, 2.4), False),
        ("door", (-0.45, 0.45, 0.2, 3.0), False),
        ("window", (-0.05, 0.05, 1.0, 2.0), False),
        ("window", (-0.5, 0.5, 1.0, 1.1), False),
    ],
)
def test_a_size_no_opening_has_is_doubted(kind: str, place: tuple, is_usual: bool) -> None:
    assert measure(outline("a.jpg", place), kind=kind, place=place).is_usual == is_usual


def test_photos_that_share_no_wall_are_measured_on_the_wall_of_each() -> None:
    """窓の粒が壁より手前にあっても、壁の面で測る。"""
    aside = (1.0, 1.6, 1.0, 2.1)
    outlines = [outline("a.jpg", WINDOW), outline("b.jpg", aside)]
    found = remeasure("window", outlines, wall_around(WINDOW), glass(WINDOW, z=-2.6), 0)
    assert found.extent.width_m == pytest.approx((1.4 + 0.6) / 2, abs=0.03)


def test_a_wall_seen_from_the_side_is_not_measured() -> None:
    side = np.random.default_rng(0).uniform([0.7, 0, -4], [0.72, 2.6, -2], (4000, 3))
    assert remeasure("window", [outline("a.jpg", WINDOW)], side, side, 0) is None
