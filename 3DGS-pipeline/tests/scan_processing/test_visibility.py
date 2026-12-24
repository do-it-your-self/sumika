import numpy as np
import pycolmap
import pytest

from scan_processing.labels.visibility import find_seen
from tests.camera_models import look_from, make_model

# 縦と横で焦点距離が違い、幅も高さも 4 の倍数ではない
CAMERA = pycolmap.Camera(model="PINHOLE", width=102, height=83, params=[90, 60, 50, 40])


def put(column: float, row: float, depth: float) -> list[float]:
    """画素（column、row）の真ん中に写る、depth（m）先の位置。"""
    return [(column + 0.5 - 50) / 90 * depth, (row + 0.5 - 40) / 60 * depth, depth]


def see(points: list[list[float]], depth_m: float = 0.05) -> list[tuple[int, int, int]]:
    """見えた粒の番号と、行と列。"""
    model = make_model({"0.jpg": look_from([0, 0, 0])}, CAMERA)
    image = model.find_image_with_name("0.jpg")
    found = find_seen(np.array(points), image, model.camera(1), depth_m)
    return [*zip(*(part.tolist() for part in found), strict=True)]


def test_tells_the_pixel_where_each_splat_is_seen() -> None:
    assert see([put(70, 20, 2), put(-1, 20, 2), put(30, 82, 3)]) == [(0, 20, 70), (2, 82, 30)]


def test_a_splat_is_hidden_only_by_one_near_it_in_the_photo() -> None:
    # 右の端に写る粒が、1 段下の、左の端に写る粒を隠さない
    assert len(see([put(101, 2, 1), put(0, 5, 2), put(101, 80, 2)])) == 3


@pytest.mark.parametrize(("depth_m", "count"), [(0.05, 1), (0.2, 2)])
def test_how_deep_to_look_can_be_chosen(depth_m: float, count: int) -> None:
    assert len(see([put(70, 20, 2), put(71, 21, 2.1)], depth_m)) == count
