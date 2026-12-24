import numpy as np
import pytest

from scan_processing.labels.voting import choose_labels, count_votes
from tests.camera_models import PINHOLE, look_from, make_model

WALL, WINDOW, CUP = 1, 24, 255
IDS = [WALL, WINDOW, CUP]
DEPTH_M = 0.05


def vote(points: list[list[float]], *views: tuple[list[float], float, np.ndarray]) -> list:
    """views は、カメラの位置と、左右の向き（度）と、画素ごとの名前の番号。"""
    model = make_model(
        {
            f"{number}.jpg": look_from(center, turn_deg)
            for number, (center, turn_deg, _) in enumerate(views)
        }
    )
    images = [model.find_image_with_name(f"{number}.jpg") for number in range(len(views))]
    seen = [
        (image, model.camera(image.camera_id), painted)
        for image, (_, _, painted) in zip(images, views, strict=True)
    ]
    return count_votes(np.array(points), seen, IDS, depth_m=DEPTH_M).tolist()


def paint(**places: tuple[int, int]) -> np.ndarray:
    """places の画素（行、列）だけに名前を付けた写真。"""
    painted = np.zeros((PINHOLE.height, PINHOLE.width), np.uint8)
    for name, (row, column) in places.items():
        painted[row, column] = {"wall": WALL, "window": WINDOW, "cup": CUP}[name]
    return painted


def test_a_splat_gets_the_name_of_the_pixel_where_it_is_seen() -> None:
    # カメラは 100×80 画素、焦点距離 90 画素。2 m 先の 0.5 m 右は、中心から 22.5 画素右に写る
    painted = paint(window=(40, 72), wall=(62, 50))
    points = [[0.5, 0, 2], [0, 0.5, 2], [0, 0, 2]]
    assert vote(points, ([0, 0, 0], 0, painted)) == [[0, 1, 0], [1, 0, 0], [0, 0, 0]]


def test_counts_the_photos_from_different_places() -> None:
    painted = paint(cup=(40, 50))
    # 1 枚目は正面から、2 枚目は横から、同じ粒を写真の真ん中に見る
    views = [([0, 0, 0], 0, painted), ([2, 0, 2], 90, painted), ([0, 0, 0], 0, paint())]
    assert vote([[0.001, 0.001, 2.001]], *views) == [[0, 0, 2]]


@pytest.mark.parametrize(
    ("depth", "is_seen"), [(2.04, True), (2.06, False), (-2, False), (0.04, False)]
)
def test_a_splat_behind_another_is_not_counted(depth: float, is_seen: bool) -> None:
    """手前の粒は、同じ画素ではなく、すぐ隣の画素に写る。"""
    in_front = [2 * 1.5 / 90, 2 * 0.5 / 90, 2]
    points = [[depth * 0.5 / 90, depth * 0.5 / 90, depth], in_front]
    painted = np.full((PINHOLE.height, PINHOLE.width), WALL, np.uint8)
    behind, front = vote(points, ([0, 0, 0], 0, painted))
    assert (behind, front) == ([int(is_seen), 0, 0], [1, 0, 0])


@pytest.mark.parametrize(
    ("x", "y", "is_seen"),
    [(-49.5, -39.5, True), (49.5, 39.5, True), (-50.5, 0, False), (50.5, 0, False)]
    + [(0, -40.5, False), (0, 40.5, False)],
)
def test_a_splat_outside_the_photo_is_not_counted(x: float, y: float, is_seen: bool) -> None:
    painted = np.full((PINHOLE.height, PINHOLE.width), WALL, np.uint8)
    assert vote([[x / 90, y / 90, 1]], ([0, 0, 0], 0, painted)) == [[int(is_seen), 0, 0]]


@pytest.mark.parametrize(
    ("votes", "label"),
    [
        ([2, 0, 0], WALL),
        ([1, 0, 0], 0),
        ([1, 0, 3], CUP),
        ([3, 4, 3], WINDOW),
        ([4, 4, 5], 0),
        ([0, 0, 0], 0),
    ],
)
def test_the_name_seen_most_is_chosen_when_it_is_sure(votes: list[int], label: int) -> None:
    chosen = choose_labels(np.array([votes], np.uint16), IDS, min_votes=2, min_share=0.4)
    assert (chosen.dtype, chosen.tolist()) == (np.uint8, [label])
