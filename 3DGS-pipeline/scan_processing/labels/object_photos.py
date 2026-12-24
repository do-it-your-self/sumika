"""物ごとに、よく写っている写真を選ぶ。"""

from collections.abc import Iterable, Sequence

import numpy as np
import pycolmap
from pydantic import BaseModel

from scan_processing.labels.files import LabeledSplats
from scan_processing.labels.visibility import find_seen
from scan_processing.parallel import map_in_threads

EDGE_PX = 8
"""写真の縁にこれより近い物は、はみ出しているとみなす。"""
NEAR_MOST = 0.9
"""名前の合う粒が、一番多い写真のこの割合まで見えていれば、同じくらいよく見えているとみなす。"""


class ObjectPhoto(BaseModel, frozen=True):
    photo: str
    """写真のファイル名。"""
    visible_splats: int
    """写っている粒の数。"""
    agreeing_splats: int
    """そのうち、写真の切り抜きの名前も、物の名前と同じ粒の数。"""
    box_px: tuple[int, int, int, int]
    """写っている粒を囲む枠の、左、上、右、下。"""
    in_frame: bool
    """物の全体が、写真からはみ出さずに写っているか。"""

    def area(self) -> int:
        left, top, right, bottom = self.box_px
        return (right - left) * (bottom - top)


def choose_photos(
    points: np.ndarray,
    splats: LabeledSplats,
    views: Iterable[tuple[pycolmap.Image, pycolmap.Camera, np.ndarray]],
    *,
    depth_m: float,
    count: int,
) -> dict[int, list[ObjectPhoto]]:
    """物の番号ごとに、よく写っている順に count 枚まで。どの写真にも写っていない物は、空になる。

    points は粒の位置で、撮影位置と同じ座標。views は、写真と、カメラと、画素ごとの名前の番号。
    depth_m は、find_seen に渡す奥行き。
    """
    objects = splats.table.objects
    label_of = np.zeros(max((each.id for each in objects), default=0) + 1, np.uint8)
    for each in objects:
        label_of[each.id] = each.label

    def look(
        view: tuple[pycolmap.Image, pycolmap.Camera, np.ndarray],
    ) -> list[tuple[int, ObjectPhoto]]:
        image, camera, painted = view
        seen, rows, columns = find_seen(points, image, camera, depth_m)
        numbers = splats.objects[seen]
        agrees = painted[rows, columns] == label_of[numbers]
        # 物ごとにまとめて並べ、1 つずつ切り出す
        order = np.argsort(numbers, kind="stable")
        found, starts = np.unique(numbers[order], return_index=True)
        return [
            (int(number), _describe(image.name, camera, rows[part], columns[part], agrees[part]))
            for number, part in zip(found, np.split(order, starts[1:]), strict=True)
            if number > 0
        ]

    photos = {each.id: [] for each in objects}
    for found in map_in_threads(look, views):
        for number, photo in found:
            photos[number].append(photo)
    return {number: rank_photos(each)[:count] for number, each in photos.items()}


def _describe(
    name: str, camera: pycolmap.Camera, rows: np.ndarray, columns: np.ndarray, agrees: np.ndarray
) -> ObjectPhoto:
    left, top, right, bottom = (
        int(edge) for edge in (columns.min(), rows.min(), columns.max(), rows.max())
    )
    return ObjectPhoto(
        photo=name,
        visible_splats=len(rows),
        agreeing_splats=np.count_nonzero(agrees),
        box_px=(left, top, right, bottom),
        in_frame=min(left, top) >= EDGE_PX
        and right < camera.width - EDGE_PX
        and bottom < camera.height - EDGE_PX,
    )


def rank_photos(photos: Sequence[ObjectPhoto]) -> list[ObjectPhoto]:
    """よく写っている順に並べる。

    名前の合う粒が多い順に並べると、遠くから撮った写真が先に来ることがある。粒は近くからと同じだけ
    見えても、物は小さい。そこで、一番多い写真と同じくらい見えているものの中では、全体が写っている
    もの、枠の大きいものを先にする。
    """
    most = max((photo.agreeing_splats for photo in photos), default=0)

    def order(photo: ObjectPhoto) -> tuple[float, ...]:
        if photo.agreeing_splats >= NEAR_MOST * most:
            return 1, photo.in_frame, photo.area(), photo.agreeing_splats
        return 0, photo.agreeing_splats, photo.in_frame, photo.area()

    return sorted(photos, key=order, reverse=True)
