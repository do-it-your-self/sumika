import numpy as np
import pytest

from scan_processing.labels.files import NO_LABEL, LabeledFile, LabeledSplats, LabelTable
from scan_processing.labels.narrowing import is_inside, keep_inside, keep_objects, measure_area
from scan_processing.labels.objects import describe_object

# へこみのある、L の形の敷地
CORNERS = [(0, 0), (4, 0), (4, 1), (1, 1), (1, 3), (0, 3)]


@pytest.mark.parametrize(
    ("place", "expected"),
    [((0.5, 0.5), True), ((3.5, 0.5), True), ((0.5, 2.5), True), ((2, 2), False)]
    + [((-0.5, 0.5), False), ((4.5, 0.5), False), ((0.5, 3.5), False), ((0.5, -0.5), False)],
)
def test_tells_which_side_of_the_border_a_place_is_on(
    place: tuple[float, float], expected: bool
) -> None:
    for corners in (CORNERS, CORNERS[::-1]):
        assert is_inside(np.array([place]), corners).tolist() == [expected]


def test_the_area_does_not_depend_on_the_direction() -> None:
    assert [measure_area(CORNERS), measure_area(CORNERS[::-1])] == [6, 6]


def label(points: np.ndarray, numbers: list[int]) -> LabeledSplats:
    """物の名前の番号は、物の番号に 10 を足したもの。物に入っていない粒の名前は 5。"""
    numbers = np.array(numbers, np.uint16)
    labels = np.where(numbers > 0, numbers + 10, 5).astype(np.uint8)
    objects = [
        describe_object(int(number), int(number) + 10, points[numbers == number])
        for number in np.unique(numbers[numbers > 0])
    ]
    table = LabelTable(
        splat=LabeledFile(file="splat.sog", sha256="0"),
        splats=len(points),
        labels=[NO_LABEL],
        objects=objects,
        method={"photos": 3},
    )
    return LabeledSplats(labels, numbers, table)


def test_takes_the_names_from_what_is_outside_the_land() -> None:
    inside, outside = [0.5, 9, 0.5], [2, 9, 2]
    points = np.array([inside, outside] + [inside] * 3 + [inside, inside, outside] + [outside] * 3)
    points[:, 1] += np.arange(len(points))
    # 物 1 は中、物 2 は境で切れて 2 粒が残り、物 3 は外
    splats = label(points, [0, 0, 1, 1, 1, 2, 2, 2, 3, 3, 3])
    left = keep_inside(splats, points, CORNERS, min_splats=2)
    assert left.labels.tolist() == [5, 0, 11, 11, 11, 12, 12, 0, 0, 0, 0]
    assert left.objects.tolist() == [0, 0, 1, 1, 1, 2, 2, 0, 0, 0, 0]
    [whole, cut] = left.table.objects
    assert whole == splats.table.objects[0]
    assert cut == describe_object(2, 12, points[5:7])
    assert left.table.method == {
        "photos": 3,
        "land": {"corners": [list(corner) for corner in CORNERS], "splats_outside": 5},
    }
    assert (left.labels.dtype, left.objects.dtype) == (np.uint8, np.uint16)


def test_what_is_left_of_an_object_may_be_too_small_to_be_one() -> None:
    points = np.array([[0.5, 0, 0.5]] * 2 + [[2, 0, 2]])
    left = keep_inside(label(points, [1, 1, 1]), points, CORNERS, min_splats=3)
    # 物ではなくなるが、残った粒の名前は合っている
    assert (left.labels.tolist(), left.objects.tolist()) == ([11, 11, 0], [0, 0, 0])
    assert left.table.objects == []


def test_keeps_only_the_objects_that_were_picked() -> None:
    points = np.arange(12.0).reshape(4, 3)
    splats = label(points, [0, 1, 2, 3])
    left = keep_objects(splats, {1, 3})
    assert (left.labels.tolist(), left.objects.tolist()) == ([5, 11, 0, 13], [0, 1, 0, 3])
    assert left.table.objects == [splats.table.objects[0], splats.table.objects[2]]
    assert left.table.method == {"photos": 3, "review": {"objects_removed": [2]}}
    # もとの値は変えない
    assert (splats.labels.tolist(), splats.objects.tolist()) == ([5, 11, 12, 13], [0, 1, 2, 3])
