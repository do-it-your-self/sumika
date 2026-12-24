import numpy as np
import pytest

from scan_processing.labels.objects import split_objects

FLOOR, CHAIR, DESK = 2, 30, 31
GAP_M = 0.04


def fill(corner: list[float], size: list[float], count: int) -> np.ndarray:
    return np.random.default_rng(count).uniform(corner, np.add(corner, size), (count, 3))


def split(*groups: tuple[int, np.ndarray], min_splats: int = 300) -> tuple[list, list]:
    """groups は、名前と粒の位置。返すのは、組ごとの物の番号と、物の一覧。"""
    points = np.concatenate([points for _, points in groups])
    labels = np.concatenate([np.full(len(points), label) for label, points in groups])
    order = np.random.default_rng(0).permutation(len(points))
    numbers, objects = split_objects(
        points[order], labels[order], [DESK, CHAIR], gap_m=GAP_M, min_splats=min_splats
    )
    back = np.empty_like(numbers)
    back[order] = numbers
    ends = np.cumsum([len(points) for _, points in groups])[:-1]
    return [sorted({*part.tolist()}) for part in np.split(back, ends)], objects


def test_groups_that_are_apart_are_different_objects() -> None:
    small = fill([0, 0, 0], [0.1, 0.1, 0.1], 400)
    large = fill([1, 0, 0], [0.1, 0.1, 0.1], 500)
    desk = fill([0, 0, 0.1], [0.1, 0.1, 0.1], 600)
    floor = fill([0, -0.1, 0], [1, 0.1, 1], 700)
    numbers, objects = split((CHAIR, small), (CHAIR, large), (DESK, desk), (FLOOR, floor))
    # 名前の順、同じ名前の中では粒の多い順。床は物に分けない
    assert numbers == [[2], [1], [3], [0]]
    assert [(each.id, each.label, each.splats) for each in objects] == [
        (1, CHAIR, 500),
        (2, CHAIR, 400),
        (3, DESK, 600),
    ]


@pytest.mark.parametrize(("count", "numbers"), [(300, [[1]]), (299, [[0]])])
def test_a_group_of_few_splats_is_not_an_object(count: int, numbers: list) -> None:
    assert split((CHAIR, fill([0, 0, 0], [0.05, 0.05, 0.05], count)))[0] == numbers


@pytest.mark.parametrize(("shift", "count"), [([1, 1, 1], 1), ([2, 0, 0], 2)])
def test_cells_that_touch_at_a_corner_are_one_object(shift: list[int], count: int) -> None:
    # 0 の両側の升目が、1 つにならないように、負の側から始める
    cell = fill([-0.079, -0.079, -0.079], [0.038, 0.038, 0.038], 400)
    other = cell + GAP_M * np.array(shift)
    assert len(split((CHAIR, np.concatenate([cell, other])))[1]) == count


def test_a_few_splats_do_not_widen_the_box() -> None:
    line = np.zeros((1001, 3))
    line[:, 0] = np.linspace(-0.5, 0.5, 1001)
    line[:, 1] = 1.23456
    [_, [found]] = split((CHAIR, line))
    assert found.box.min == (-0.48, 1.235, 0)
    assert found.box.max == (0.48, 1.235, 0)
