import numpy as np
import pycolmap
import pytest

from scan_processing.images.close_up import Cut
from scan_processing.scene.photo_measure import (
    Extent,
    View,
    Wall,
    find_near,
    find_wall,
    look_through,
    measure_box,
    measure_mask,
    reaches_border,
    stand_on,
)
from tests.camera_models import look_from, make_model

LENS = pycolmap.Camera(model="PINHOLE", width=800, height=600, params=[500, 500, 400, 300])
# ブラウザーの座標では、カメラは高さ 1.6 m から、z が小さくなるほうを見る
WALL = Wall(np.array([0, 0, -3.0]), np.array([0, 0, 1.0]))
AHEAD = np.array([0, 0, -1.0])


def view_from(turn_deg: float = 0, center: tuple[float, ...] = (0, -1.6, 0)) -> View:
    model = make_model({"a.jpg": look_from(center, turn_deg)}, LENS)
    return View(model.image(11), model.camera(1))


def project(view: View, points: np.ndarray, turn_deg: float = 0) -> np.ndarray:
    """ブラウザーの座標の点が写る画素。"""
    pose = look_from(view.center * (1, -1, -1), turn_deg).matrix()
    x, y, depth = pose @ np.vstack([(points * (1, -1, -1)).T, np.ones(len(points))])
    return np.column_stack([500 * x / depth + 400, 500 * y / depth + 300])


def paint(corners: np.ndarray) -> np.ndarray:
    """四角形の中の画素。corners は、左上から時計回り。"""
    y, x = np.mgrid[:600, :800] + 0.5
    inside = np.ones((600, 800), bool)
    for (x0, y0), (x1, y1) in zip(corners, np.roll(corners, -1, axis=0), strict=True):
        inside &= (x1 - x0) * (y - y0) - (y1 - y0) * (x - x0) >= 0
    return inside


def window(left: float, right: float, bottom: float, top: float) -> np.ndarray:
    return np.array([[left, top, -3], [right, top, -3], [right, bottom, -3], [left, bottom, -3]])


@pytest.mark.parametrize("turn_deg", [0, 20, -20])
def test_measures_a_window_on_the_wall(turn_deg: float) -> None:
    view = view_from(turn_deg)
    mask = paint(project(view, window(-0.6, 0.8, 1.0, 2.1), turn_deg))
    extent = measure_mask(view, mask, WALL)
    assert extent.width_m == pytest.approx(1.4, abs=0.03)
    assert (extent.bottom_m, extent.top_m) == pytest.approx((1.0, 2.1), abs=0.02)
    assert extent.height_m == pytest.approx(1.1, abs=0.03)


def test_a_box_is_measured_at_the_middle_of_its_edges() -> None:
    view = view_from()
    (left, top), _, (right, bottom), _ = project(view, window(-0.6, 0.8, 1.0, 2.1)) - 0.5
    extent = measure_box(view, (left, top, right, bottom), WALL)
    assert extent.width_m == pytest.approx(1.4)
    assert (extent.bottom_m, extent.top_m) == pytest.approx((1.0, 2.1))


def test_a_wall_seen_from_the_side_or_behind_is_not_measured() -> None:
    view = view_from()
    box = (390, 290, 410, 310)
    for slant_deg, measured in ((69, True), (71, False)):
        turned = np.array([np.sin(np.radians(slant_deg)), 0, np.cos(np.radians(slant_deg))])
        assert (measure_box(view, box, Wall(WALL.point, turned)) is not None) == measured
    assert measure_box(view, box, Wall(-WALL.point, WALL.normal)) is None


def scatter(x: tuple, y: tuple, z: tuple, count: int) -> np.ndarray:
    return np.random.default_rng(0).uniform(*zip(x, y, z, strict=True), (count, 3))


def test_the_wall_is_the_widest_plane_and_not_the_densest() -> None:
    turned = np.array([np.sin(0.3), 0, np.cos(0.3)])
    wall = scatter((-1, 1), (0, 2.4), (-0.01, 0.01), 600)
    wall = wall @ np.array([np.cross([0, 1, 0], turned), [0, 1, 0], turned]) + [0, 0, -3]
    lamp = scatter((0.2, 0.3), (1, 1.1), (-2.01, -2), 900)
    found = find_wall(np.concatenate([lamp, wall]), AHEAD)
    assert abs(found.normal @ turned) == pytest.approx(1, abs=0.001)
    assert (found.point - [0, 0, -3]) @ turned == pytest.approx(0, abs=0.01)
    assert found.along @ found.normal == pytest.approx(0)


def test_a_wall_along_the_line_of_sight_is_not_taken() -> None:
    side = scatter((0.5, 0.51), (0, 2.4), (-3, -1), 900)
    assert find_wall(side, AHEAD) is None
    assert find_wall(np.empty((0, 3)), AHEAD) is None
    # 升目を 20 個は覆わない
    assert find_wall(scatter((0, 0.15), (1, 1.15), (-3, -2.99), 900), AHEAD) is None


def test_the_wall_is_looked_for_just_around_the_opening() -> None:
    view = view_from()
    mask = paint(project(view, window(-0.5, 0.5, 1.0, 2.0)))
    # 帯の広さは、窓の 6 % で 6 cm
    beside, inside, away = [0.53, 1.5, -3], [0, 1.5, -3], [0.7, 1.5, -3]
    behind = view.center + 1.3 * (np.array(beside) - view.center)
    assert view.find_around(mask, np.array([inside, away, behind, beside])).tolist() == [3]
    assert view.find_around(mask, np.array([inside, away, behind])).tolist() == [2]


def test_only_the_splats_near_the_opening_can_be_its_wall() -> None:
    points = np.array([[0, 0, 0], [2.9, 0, 0], [3.1, 0, 0], [5.9, 0, 0]], float)
    opening = np.array([[-0.05, 0, 0], [0, 0, 0]], float)
    assert find_near(points, opening).tolist() == points[:2].tolist()


def test_a_cut_out_picture_is_measured_like_the_photo() -> None:
    model = make_model({"a.jpg": look_from([0, -1.6, 0])}, LENS)
    cut = Cut(left=250, top=150, scale_x=0.5, scale_y=0.52, width=700, height=400)
    view = View(model.image(11), look_through(cut, model.camera(1)))
    (left, top), _, (right, bottom), _ = project(view, window(-0.6, 0.8, 1.0, 2.1))
    placed = np.array([left - 250, top - 150, right - 250, bottom - 150])
    extent = measure_box(view, placed / [0.5, 0.52, 0.5, 0.52] - 0.5, WALL)
    assert extent.width_m == pytest.approx(1.4)
    assert (extent.bottom_m, extent.top_m) == pytest.approx((1.0, 2.1))


def test_a_cut_photo_looks_the_same_way_as_the_whole_one() -> None:
    model, camera = make_model({"a.jpg": look_from((0, -1.6, 0), 20)}, LENS), LENS
    whole = View(model.image(11), camera)
    cut = Cut(left=250, top=150, width=400, height=300, scale_x=0.5, scale_y=0.5)
    part = View(model.image(11), look_through(cut, camera))
    seen = part.look_along(np.array([[100.0, 40.0]]))
    assert seen == pytest.approx(whole.look_along(np.array([[299.75, 169.75]])))


def test_a_mask_that_reaches_the_border_is_cut_off() -> None:
    mask = np.zeros((60, 80), bool)
    mask[3:20, 10:20] = True
    assert not reaches_border(mask)
    mask[2, 10] = True
    assert reaches_border(mask)


def test_a_door_is_put_on_the_floor() -> None:
    """壁を遠くに見積もると、ドアは大きく、下端は床より低くなる。"""
    view = view_from()
    seen = Extent(width_m=0.9 * 1.2, bottom_m=1.6 - 1.2 * 1.6, top_m=1.6 + 1.2 * 0.4)
    extent = stand_on(view, seen, 0)
    assert (extent.width_m, extent.bottom_m, extent.top_m) == pytest.approx((0.9, 0, 2.0))
