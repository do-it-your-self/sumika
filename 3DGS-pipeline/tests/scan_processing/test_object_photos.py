import numpy as np
import pytest

from scan_processing.labels.files import (
    NO_LABEL,
    Box,
    LabeledFile,
    LabeledSplats,
    LabelTable,
    SplatObject,
)
from scan_processing.labels.object_photos import ObjectPhoto, choose_photos, rank_photos
from tests.camera_models import PINHOLE, look_from, make_model

WINDOW, CHAIR = 9, 30


def make_photo(name: str, agreeing: int, width: int = 10, in_frame: bool = True) -> ObjectPhoto:
    return ObjectPhoto(
        photo=name,
        visible_splats=1000,
        agreeing_splats=agreeing,
        box_px=(0, 0, width, 10),
        in_frame=in_frame,
    )


def test_a_close_photo_of_the_whole_object_comes_first() -> None:
    photos = [
        make_photo("few", 89, width=90),
        make_photo("far", 100, width=20),
        make_photo("near", 90, width=50),
        make_photo("cut", 99, width=80, in_frame=False),
        make_photo("fewer", 10),
    ]
    assert [photo.photo for photo in rank_photos(photos)] == ["near", "far", "cut", "few", "fewer"]


def label(numbers: list[int]) -> LabeledSplats:
    """物 1 は窓、物 2 は椅子、物 3 はどこにも写っていない椅子。"""
    box = Box(min=(0, 0, 0), max=(1, 1, 1))
    labels = {1: WINDOW, 2: CHAIR, 3: CHAIR}
    objects = [
        SplatObject(id=number, label=label, splats=1, box=box) for number, label in labels.items()
    ]
    table = LabelTable(
        splat=LabeledFile(file="splat.sog", sha256="0"),
        splats=len(numbers),
        labels=[NO_LABEL],
        objects=objects,
        method={},
    )
    splat_labels = np.array([labels.get(number, 0) for number in numbers], np.uint8)
    return LabeledSplats(splat_labels, np.array(numbers, np.uint16), table)


def test_describes_how_each_object_is_seen_in_each_photo() -> None:
    # カメラは 100×80 画素、焦点距離 90 画素。2 m 先の 0.2 m は、9 画素にあたる
    points = np.array(
        [[-0.79, 0.01, 2], [-0.39, 0.41, 2], [0.01, 0.01, 2], [0.41, 0.01, 2], [0, 0, -3]]
    )
    splats = label([1, 1, 2, 0, 3])
    painted = np.zeros((PINHOLE.height, PINHOLE.width), np.uint8)
    painted[:, :20] = WINDOW
    painted[:, 20:] = CHAIR
    model = make_model({"7.jpg": look_from([0, 0, 0]), "8.jpg": look_from([0.8, 0, 0])})
    views = [
        (model.find_image_with_name(name), model.camera(1), painted) for name in ("7.jpg", "8.jpg")
    ]
    found = choose_photos(points, splats, views, depth_m=0.05, count=5)
    # 窓の粒 2 つは、1 枚目では左から 14 画素目と 32 画素目に写る。32 画素目の切り抜きは椅子
    window = ObjectPhoto(
        photo="7.jpg", visible_splats=2, agreeing_splats=1, box_px=(14, 40, 32, 58), in_frame=True
    )
    # 2 枚目では、右の 1 つだけが写真に入る
    assert found == {
        1: [window],
        2: [
            ObjectPhoto(
                photo=name,
                visible_splats=1,
                agreeing_splats=agreeing,
                box_px=(column, 40, column, 40),
                in_frame=True,
            )
            for name, column, agreeing in (("7.jpg", 50, 1), ("8.jpg", 14, 0))
        ],
        3: [],
    }
    first_only = choose_photos(points, splats, views, depth_m=0.05, count=1)
    assert [photo.photo for photo in first_only[2]] == ["7.jpg"]


def photograph(points: list[list[float]], depth_m: float = 0.05) -> ObjectPhoto:
    """物 1 の粒 points を、正面から 1 枚撮る。"""
    model = make_model({"7.jpg": look_from([0, 0, 0])})
    painted = np.zeros((PINHOLE.height, PINHOLE.width), np.uint8)
    view = (model.find_image_with_name("7.jpg"), model.camera(1), painted)
    splats = label([1] * len(points))
    [photo] = choose_photos(np.array(points), splats, [view], depth_m=depth_m, count=5)[1]
    return photo


@pytest.mark.parametrize(
    ("place", "in_frame"),
    [((8, 40), True), ((7, 40), False), ((91, 40), True), ((92, 40), False)]
    + [((50, 8), True), ((50, 7), False), ((50, 71), True), ((50, 72), False)],
)
def test_an_object_near_the_edge_of_the_photo_may_be_cut(
    place: tuple[int, int], in_frame: bool
) -> None:
    column, row = place
    photo = photograph([[(column + 0.5 - 50) / 90 * 2, (row + 0.5 - 40) / 90 * 2, 2]])
    assert (photo.box_px, photo.in_frame) == ((column, row, column, row), in_frame)


@pytest.mark.parametrize(("depth_m", "visible"), [(0.05, 1), (0.1, 2)])
def test_splats_behind_the_nearest_one_are_not_seen(depth_m: float, visible: int) -> None:
    assert photograph([[0, 0, 2], [0, 0, 2.08]], depth_m).visible_splats == visible
