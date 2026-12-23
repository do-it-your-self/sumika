"""歩いた道筋を区間に分け、区間ごとに、正しい場所からのずれを目印で測る。

窓の外の遠い景色のような弱い手がかりだけでつながった区間は、中の写真どうしの位置は合っているのに、
区間が丸ごと、違う場所に違う大きさで置かれることがある。丸ごと動かせば、正しい場所に戻せる。
"""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass
from itertools import combinations, groupby, pairwise

import numpy as np
import pycolmap
from scipy.spatial.transform import Rotation

from scan_processing.cameras.reference import ReferenceScan

# 前の写真からこれより離れ、人が歩くより速く動いていたら、道筋はそこで切れている
JUMP_M = 3.0
JUMP_M_PER_S = 3.0
GAP_S = 10.0
# 目印と同じ点を写した写真のうち、この割合より多くが区間の中にあれば、その区間のずれを測るのに使う
MIN_SHARE = 0.6
# 動かし方は、向きと位置がこの範囲でそろう目印が MIN_CLOSE 枚以上あるときだけ決まる
CLOSE_DEG = 3.0
CLOSE_M = 0.25
MIN_CLOSE = 3
# 目印どうしがこれより近いと、大きさは決まらない
MIN_SPAN_M = 0.5
MAX_FITS = 10
# 動かす量がこれより小さい区間は、正しい場所にある
IN_PLACE_M = 0.05
IN_PLACE_DEG = 1.0


@dataclass(frozen=True)
class Landmark:
    name: str
    found: pycolmap.Rigid3d
    """モデルの中での位置と向き。"""
    known: pycolmap.Rigid3d
    """分かっている位置と向き。"""
    seen_with: Mapping[int, int]
    """区間の番号ごとの、目印に写っている点を写した写真の延べ枚数。"""

    @property
    def section(self) -> int:
        """目印と同じ場所を、一番多く写している区間。"""
        return max(self.seen_with, key=self.seen_with.get)

    def share(self, sections: Collection[int]) -> float:
        return sum(self.seen_with.get(number, 0) for number in sections) / sum(
            self.seen_with.values()
        )


@dataclass(frozen=True)
class Fit:
    """区間を正しい場所に戻す動かし方。"""

    sections: tuple[int, ...]
    """どの区間に写っている目印から求めたか。"""
    transform: pycolmap.Sim3d
    landmarks: int
    close: int
    """動かすと、分かっている位置に重なる目印の枚数。"""

    def miss(self, landmark: Landmark) -> float:
        """動かしたあとの、目印の分かっている位置からのずれ（m）。"""
        moved = self.transform * landmark.found.tgt_origin_in_src()
        return float(np.linalg.norm(moved - landmark.known.tgt_origin_in_src()))

    @property
    def scale(self) -> float:
        return float(self.transform.scale)

    @property
    def turn_deg(self) -> float:
        return float(np.degrees(self.transform.rotation.angle()))


@dataclass(frozen=True)
class Section:
    """途切れずに続く道筋。"""

    number: int
    photos: tuple[str, ...]
    """動画の写真の名前。撮った順に並ぶ。"""
    start_s: float
    end_s: float
    fit: Fit | None
    """この区間だけに写っている目印から求めた動かし方。目印が足りなければ None。"""
    moves_m: float | None
    """fit で動く距離の中央値。"""

    @property
    def in_place(self) -> bool:
        """正しい場所にあることが、確かめられているか。"""
        return (
            self.fit is not None and self.moves_m < IN_PLACE_M and self.fit.turn_deg < IN_PLACE_DEG
        )


@dataclass(frozen=True)
class Walk:
    sections: tuple[Section, ...]
    landmarks: tuple[Landmark, ...]

    def fits_for(self, section: Section) -> list[Fit]:
        """自分の目印だけでは動かし方が決まらない区間に、当てはめてみる動かし方。

        前後で一番近い、動かし方の決まった区間のものと、決まらない区間が続く所を 1 つの区間と
        見なして求めたもの。
        """
        before = [other.fit for other in self.sections[: section.number] if other.fit]
        after = [other.fit for other in self.sections[section.number + 1 :] if other.fit]
        fits = [*before[-1:], *after[:1]]
        for run in self._runs_without_fit():
            for first, last in combinations(run, 2):
                if first <= section.number <= last:
                    fit = find_fit(self.landmarks, tuple(range(first, last + 1)))
                    if fit is not None:
                        fits.append(fit)
        return fits

    def unchecked(self) -> list[tuple[Section, ...]]:
        """正しい場所にあると確かめられていない区間を、続いたものごとにまとめる。"""
        groups = groupby(self.sections, key=lambda section: section.in_place)
        return [tuple(group) for in_place, group in groups if not in_place]

    def _runs_without_fit(self) -> list[list[int]]:
        groups = groupby(self.sections, key=lambda section: section.fit is None)
        return [[section.number for section in group] for no_fit, group in groups if no_fit]


def find_walk(
    model: pycolmap.Reconstruction, times: Mapping[str, float], reference: ReferenceScan
) -> Walk:
    """times は、動画の写真の名前ごとの撮った時刻（秒）。model には、目印の写真も入っている。"""
    images = [model.image(image_id) for image_id in model.reg_image_ids()]
    photos = sorted((image for image in images if image.name in times), key=lambda i: times[i.name])
    centers = {image.name: image.projection_center() for image in photos}
    parts = split_walk([(times[name], center) for name, center in centers.items()])
    names = list(centers)
    section_of = {}
    for number, part in enumerate(parts):
        section_of |= {photos[index].image_id: number for index in part}
    landmarks = tuple(
        Landmark(image.name, image.cam_from_world(), reference.poses[image.name], seen_with)
        for image in images
        if image.name in reference.poses
        and (seen_with := _count_seen_with(model, image, section_of))
    )
    sections = []
    for number, part in enumerate(parts):
        fit = find_fit(landmarks, (number,))
        inside = names[part.start : part.stop]
        sections.append(
            Section(
                number=number,
                photos=tuple(inside),
                start_s=times[inside[0]],
                end_s=times[inside[-1]],
                fit=fit,
                moves_m=_measure_move(fit, np.array([centers[name] for name in inside])),
            )
        )
    return Walk(tuple(sections), landmarks)


def split_walk(steps: Sequence[tuple[float, np.ndarray]]) -> list[range]:
    """steps は、撮った順に並んだ、時刻（秒）と位置（m）。途切れずに続く範囲ごとに分ける。"""
    starts = [0]
    for index, ((before_s, before), (after_s, after)) in enumerate(pairwise(steps), start=1):
        elapsed = after_s - before_s
        distance = np.linalg.norm(after - before)
        jumped = distance > JUMP_M and distance > JUMP_M_PER_S * elapsed
        if jumped or elapsed > GAP_S:
            starts.append(index)
    return [range(start, stop) for start, stop in pairwise([*starts, len(steps)])]


def _count_seen_with(
    model: pycolmap.Reconstruction, landmark: pycolmap.Image, section_of: Mapping[int, int]
) -> Counter[int]:
    seen_with = Counter()
    for point in landmark.points2D:
        if point.has_point3D():
            track = model.point3D(point.point3D_id).track
            seen = (section_of.get(element.image_id) for element in track.elements)
            seen_with.update(number for number in seen if number is not None)
    return seen_with


def _measure_move(fit: Fit | None, centers: np.ndarray) -> float | None:
    if fit is None:
        return None
    return float(np.median(np.linalg.norm(fit.transform * centers - centers, axis=1)))


def find_fit(landmarks: Sequence[Landmark], sections: tuple[int, ...]) -> Fit | None:
    """sections を 1 つの区間と見なして、正しい場所に戻す動かし方を求める。

    目印が数枚だと、位置だけでは向きが決まらない。写真の向きも分かっているので、先に向きを決めて
    から、大きさと位置を決める。
    """
    mine = [landmark for landmark in landmarks if landmark.share(sections) >= MIN_SHARE]
    if len(mine) < MIN_CLOSE:
        return None
    turns = Rotation.from_quat(
        [(mark.known.rotation.inverse() * mark.found.rotation).quat for mark in mine]
    )
    agree = max(
        ((turns * turn.inv()).magnitude() <= np.radians(CLOSE_DEG) for turn in turns),
        key=np.count_nonzero,
    )
    turn = turns[agree].mean()
    found = turn.apply([mark.found.tgt_origin_in_src() for mark in mine])[agree]
    known = np.array([mark.known.tgt_origin_in_src() for mark in mine])[agree]

    scale, shift = _guess_scale_and_shift(found, known)
    close = np.zeros(len(found), bool)
    for _ in range(MAX_FITS):
        previous = close
        misses = np.linalg.norm(scale * found + shift - known, axis=1)
        close = misses <= CLOSE_M
        if np.count_nonzero(close) < MIN_CLOSE:
            return None
        if (close == previous).all():
            break
        scale, shift = _fit_scale_and_shift(found[close], known[close], scale)
    transform = pycolmap.Sim3d(scale, pycolmap.Rotation3d(turn.as_quat()), shift)
    return Fit(sections, transform, len(mine), int(np.count_nonzero(close)))


def _guess_scale_and_shift(found: np.ndarray, known: np.ndarray) -> tuple[float, np.ndarray]:
    """間違った位置の目印が混ざっていても、引きずられにくい見当。"""
    first, second = np.triu_indices(len(known), k=1)
    spans = np.linalg.norm(known[first] - known[second], axis=1)
    found_spans = np.linalg.norm(found[first] - found[second], axis=1)
    far = spans >= MIN_SPAN_M
    scale = 1.0
    if far.any():
        scale = np.median(spans[far] / found_spans[far])
    return scale, np.median(known - scale * found, axis=0)


def _fit_scale_and_shift(
    found: np.ndarray, known: np.ndarray, scale: float
) -> tuple[float, np.ndarray]:
    """ずれの合計が一番小さくなる値。大きさが決まらないときは、scale のままにする。"""
    if np.ptp(known, axis=0).max() >= MIN_SPAN_M:
        spread = found - found.mean(axis=0)
        scale = (spread * known).sum() / (spread**2).sum()
    return scale, known.mean(axis=0) - scale * found.mean(axis=0)
