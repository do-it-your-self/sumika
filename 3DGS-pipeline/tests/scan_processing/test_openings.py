import numpy as np
import pytest

from scan_processing.scene.openings import (
    OpeningBox,
    find_ground_below,
    find_neighbours,
    measure_box,
)


def fill(low: list[float], high: list[float], count: int = 4000) -> np.ndarray:
    return np.random.default_rng(0).uniform(low, high, (count, 3))


def turn(points: np.ndarray, degrees: float) -> np.ndarray:
    """縦の軸のまわりに回す。"""
    cos, sin = np.cos(np.radians(degrees)), np.sin(np.radians(degrees))
    return points @ np.array([[cos, 0, sin], [0, 1, 0], [-sin, 0, cos]])


# 幅 2 m、高さ 1 m、下端は 1 m
WINDOW = fill([-1, 1, -0.05], [1, 2, 0.05])
BOX = measure_box(WINDOW)


@pytest.mark.parametrize("degrees", [0, 30, 90, 200])
def test_measures_a_window_in_any_direction(degrees: float) -> None:
    box = measure_box(turn(WINDOW, degrees) + [5, 0, 7])
    # 端の 2 % ずつを除くので、少し小さくなる
    assert box.size_m == pytest.approx([1.92, 0.96, 0.096], abs=0.02)
    assert box.center == pytest.approx([5, 1.5, 7], abs=0.02)
    assert (box.low[1], box.high[1]) == pytest.approx((1.02, 1.98), abs=0.01)
    along = turn(np.array([[1.0, 0, 0]]), degrees)[0]
    assert abs(box.axes[0] @ along) == pytest.approx(1, abs=0.001)
    assert box.axes[1].tolist() == [0, 1, 0]
    assert box.axes @ box.axes.T == pytest.approx(np.eye(3), abs=1e-9)


def test_tells_how_soft_the_edges_are() -> None:
    # 2 % から 5 % までの、幅の 3 %。奥行きは、一番小さい値にする
    assert BOX.softness_m == pytest.approx([0.06, 0.03, 0.01], abs=0.005)


@pytest.mark.parametrize("width_m", [0.5, 1.7, 3.0])
def test_the_real_size_is_within_the_softness(width_m: float) -> None:
    box = measure_box(fill([-width_m / 2, 1, -0.02], [width_m / 2, 3, 0.02]))
    assert (abs(box.size_m[:2] - [width_m, 2]) <= box.size_softness_m[:2]).all()
    assert abs(box.low[1] - 1) <= box.softness_m[1]
    assert abs(box.high[1] - 3) <= box.softness_m[1]


def test_a_few_splats_floating_far_away_do_not_widen_the_window() -> None:
    box = measure_box(np.concatenate([WINDOW, fill([-1, 5, 0], [1, 6, 0], 40)]))
    assert box.size_m[1] == pytest.approx(0.97, abs=0.02)


@pytest.mark.parametrize(
    ("size_m", "is_scrap"), [((0.24, 1, 0), True), ((1, 0.24, 0), True), ((0.25, 0.25, 0), False)]
)
def test_a_tiny_window_is_a_scrap(size_m: tuple[float, ...], is_scrap: bool) -> None:
    box = OpeningBox(np.eye(3), np.zeros(3), np.array(size_m), np.zeros(3))
    assert box.is_scrap() == is_scrap


def test_the_ground_is_measured_where_it_is_nearest() -> None:
    near = np.column_stack([np.zeros(200), np.linspace(-0.1, 0.1, 200), np.full(200, 1.5)])
    far = np.column_stack([np.zeros(500), np.full(500, -2.0), np.full(500, 2.9)])
    ground = find_ground_below(BOX, np.concatenate([far, near]))
    assert (ground.height_m, ground.spread_m) == pytest.approx((0, 0.05), abs=0.002)


@pytest.mark.parametrize(("count", "away_m"), [(19, 1), (20, 3.1)])
def test_the_ground_is_unknown_without_enough_splats_nearby(count: int, away_m: float) -> None:
    assert find_ground_below(BOX, np.tile([0, 0, away_m], (count, 1))) is None
    assert find_ground_below(BOX, np.tile([0, 0, 2.9], (20, 1))) is not None


def test_what_is_near_and_what_is_below() -> None:
    others = {
        7: fill([-0.2, 0, 0.5], [0.2, 0.6, 0.9]),  # 真下の台
        3: fill([-0.2, 1.2, 0.3], [0.2, 1.6, 0.4]),  # 窓の前の、高い棚
        5: fill([1.4, 0, 0], [1.6, 0.6, 0.1]),  # 横にずれた台
        6: fill([-0.2, 0, 1.2], [0.2, 0.6, 1.4]),  # 離れた台
        9: fill([0, 0, 4], [1, 1, 5]),  # 遠い物
    }
    found = find_neighbours(BOX, WINDOW, others)
    assert [each.number for each in found] == [3, 5, 7, 6]
    assert [each.number for each in found if each.is_below] == [7]
    table = found[2]
    assert table.apart_m == pytest.approx(0.45, abs=0.03)
    assert table.distance_m == pytest.approx(np.hypot(0.45, 0.4), abs=0.05)
    assert table.drop_m == pytest.approx(1.02 - 0.588, abs=0.01)


def test_a_table_a_little_beside_the_window_is_still_below() -> None:
    def is_below(middle_m: float) -> bool:
        table = fill([middle_m - 0.05, 0, 0.5], [middle_m + 0.05, 0.6, 0.6])
        [found] = find_neighbours(BOX, WINDOW, {2: table})
        return found.is_below

    # 窓の端は 0.96 m
    assert (is_below(1.2), is_below(-1.2), is_below(1.32)) == (True, True, False)


def test_a_huge_object_is_measured_from_some_of_its_splats() -> None:
    [found] = find_neighbours(BOX, WINDOW, {2: fill([-0.2, 0, 0.5], [0.2, 0.6, 0.9], 9000)})
    assert found.apart_m == pytest.approx(0.45, abs=0.03)
