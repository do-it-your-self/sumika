import numpy as np
import pycolmap
import pytest

from scan_processing.scene.levels import (
    Level,
    Surroundings,
    find_level_under,
    find_levels,
    find_steps,
    fit_plane,
    look_around,
)
from tests.camera_models import look_from


def stand(height_m: float, count: int, spread_m: float = 0) -> np.ndarray:
    """同じ高さの足元を count か所。"""
    heights = height_m + np.linspace(-spread_m, spread_m, count)
    return np.column_stack([np.arange(count) * 0.2, heights, np.zeros(count)])


def scatter_floor(x: tuple[float, float], y: float, count: int = 6000) -> np.ndarray:
    chance = np.random.default_rng(0)
    return np.column_stack(
        [chance.uniform(*x, count), np.full(count, y), chance.uniform(-1, 1, count)]
    )


def walk(places: list[list[float]]) -> list[pycolmap.Rigid3d]:
    return [look_from(place) for place in places]


def test_a_step_is_taken_every_20_cm_walked() -> None:
    # y は下を向く。床は 0.3 の高さで、頭はその 1.6 m 上
    places = [[0.03 * k, -1.3, 0.2] for k in range(41)]
    # 立ち止まって撮った分は、数えない
    path = walk(places[:20] + [places[20]] * 50 + places[21:])
    steps = find_steps(path, scatter_floor((-1, 3), 0.3))
    assert steps[:, 0] == pytest.approx(np.arange(6) * 0.21, abs=0.001)
    # 足元は、y が上を向く座標で返す
    assert steps[:, 1] == pytest.approx(-0.3, abs=0.03)
    assert steps[:, 2] == pytest.approx(-0.2)


def test_climbing_in_place_is_a_step() -> None:
    path = walk([[0, -1.6, 0], [0, -1.8, 0], [0, -1.95, 0]])
    assert len(find_steps(path, scatter_floor((-1, 1), 0))) == 2


def test_a_place_without_a_floor_is_left_out() -> None:
    path = walk([[0, -1.6, 0], [50, -1.6, 0]])
    assert len(find_steps(path, scatter_floor((-1, 1), 0))) == 1
    assert find_steps(path[1:], scatter_floor((-1, 1), 0)).shape == (0, 3)


def test_levels_are_where_people_walked_at_the_same_height() -> None:
    steps = np.concatenate(
        [stand(2.7, 60), stand(0, 100, spread_m=0.08), stand(0.5, 40), stand(1.5, 39)]
    )
    levels = find_levels(steps)
    # 39 か所しか無い高さは、階段の途中とみなす
    assert [level.height_m for level in levels] == pytest.approx([0, 0.5, 2.7], abs=0.001)
    assert [len(level.steps) for level in levels] == [100, 40, 60]
    assert levels[0].spread_m == pytest.approx(0.04, abs=0.002)


def test_heights_close_to_a_level_are_not_another_level() -> None:
    levels = find_levels(np.concatenate([stand(0, 100), stand(0.29, 90)]))
    assert [level.height_m for level in levels] == [0]
    assert len(find_levels(np.concatenate([stand(0, 100), stand(0.31, 90)]))) == 2


def test_the_first_stair_is_not_part_of_the_floor() -> None:
    [level] = find_levels(np.concatenate([stand(0, 100), stand(0.2, 30)]))
    assert len(level.steps) == 100


def test_no_steps_have_no_level() -> None:
    assert find_levels(np.empty((0, 3))) == []


def test_only_the_splats_near_the_steps_tell_what_a_level_is() -> None:
    level = Level(0.0, 0.0, np.array([[0.0, 0, 0]]))
    points = np.array(
        [
            [0.9, 0, 0],  # 地面
            [0, 0.29, 0.9],  # 床
            [0, -0.29, 0],  # 床
            [1.1, 0, 0],  # 遠い地面
            [0, 0.31, 0],  # 高い所の地面
            [0, 0, 0.1],  # 壁
        ]
    )
    outdoor = np.array([1, 0, 0, 1, 1, 0], bool)
    indoor = np.array([0, 1, 1, 0, 0, 0], bool)
    around = look_around(level, points, outdoor, indoor)
    assert around.outdoor.tolist() == [[0.9, 0, 0]]
    assert around.indoor.tolist() == [[0, 0.29, 0.9], [0, -0.29, 0]]


@pytest.mark.parametrize(
    ("outdoor", "indoor", "share"),
    [(5, 15, 0.25), (20, 0, 1), (0, 20, 0), (5, 14, None), (0, 0, None)],
)
def test_too_few_splats_do_not_tell_what_a_level_is(
    outdoor: int, indoor: int, share: float | None
) -> None:
    around = Surroundings(np.zeros((outdoor, 3)), np.zeros((indoor, 3)))
    assert around.outdoor_share() == share


def test_a_slope_is_fitted_without_what_stands_on_it() -> None:
    chance = np.random.default_rng(0)
    x, z = chance.uniform(-2, 2, (2, 1000))
    ground = np.column_stack([x, 0.1 * x + 1 + chance.normal(0, 0.01, 1000), z])
    ground[:80, 1] += 0.3
    plane = fit_plane(ground)
    assert plane.normal == pytest.approx(np.array([-0.1, 1, 0]) / np.hypot(0.1, 1), abs=0.005)
    assert (plane.point - [0, 1, 0]) @ plane.normal == pytest.approx(0, abs=0.005)
    assert plane.residual_m == pytest.approx(0.0067, abs=0.002)


@pytest.mark.parametrize(
    ("bottom_m", "order"), [(-0.21, None), (-0.19, 0), (0.29, 0), (0.31, 1), (9, 1)]
)
def test_an_object_is_on_the_highest_level_under_it(bottom_m: float, order: int | None) -> None:
    levels = [Level(height, 0.0, np.empty((0, 3))) for height in (0.0, 0.5)]
    assert find_level_under(levels, bottom_m) == order
