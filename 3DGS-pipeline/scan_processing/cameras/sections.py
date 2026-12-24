"""歩いた道筋を区間に分け、区間ごとに、正しい場所からのずれを目印で測る。

窓の外の遠い景色のような弱い手がかりだけでつながった区間は、中の写真どうしの位置は合っているのに、
区間が丸ごと、違う場所に違う大きさで置かれることがある。丸ごと動かせば、正しい場所に戻せる。
"""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from dataclasses import dataclass, replace
from itertools import combinations, groupby, pairwise

import numpy as np
import pycolmap
from scipy.spatial.transform import Rotation

from scan_processing.cameras.reference import ReferenceScan

# 前後 AROUND 枚ずつの写真に比べて、急に速く動いていたら、道筋はそこで切れている。写真の間隔や歩く
# 速さは動画ごとに違い、間違った場所に置かれた区間は大きさも変わるので、決まった速さとは比べない。
# JUMP_M より近い写真どうしは、位置の少しの揺れでも速く見えるので、切れているとは見なさない
JUMP_M = 1.5
JUMP_TIMES = 5
AROUND = 10
GAP_S = 10.0
# 目印と同じ点を写した写真のうち、この割合より多くが区間の中にあれば、その区間のずれを測るのに使う
MIN_SHARE = 0.6
# 動かし方は、向きと位置がこの範囲でそろう目印が MIN_CLOSE 枚以上あるときだけ決まる
CLOSE_DEG = 3.0
CLOSE_M = 0.25
MIN_CLOSE = 3
# 目印がこれより狭い所に集まっていると、大きさが決まらず、離れた写真がずれる
MIN_SPAN_M = 0.5
MAX_FITS = 10
# 3 m 先で 0.1 m になる角度
IN_PLACE_DEG = 2.0


@dataclass(frozen=True)
class Landmark:
    name: str
    found: pycolmap.Rigid3d
    """モデルの中での位置と向き。"""
    known: pycolmap.Rigid3d
    """分かっている位置と向き。"""
    seen_with: Mapping[int, int]
    """区間の番号ごとの、目印に写っている点を写した写真の延べ枚数。"""
    photos: frozenset[str]
    """目印に写っている点を 1 つでも写した、動画の写真の名前。"""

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
    """どの区間に写っている目印から求めたか。動かさないときは空。"""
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

    def is_in_place(self, close_m: float) -> bool:
        """正しい場所から close_m 以内にあると、分かっているか。"""
        return (
            self.fit is not None and self.moves_m <= close_m and self.fit.turn_deg <= IN_PLACE_DEG
        )


@dataclass(frozen=True)
class Walk:
    sections: tuple[Section, ...]
    landmarks: tuple[Landmark, ...]

    def fits_for(self, section: Section) -> list[Fit]:
        """自分の目印だけでは動かし方が決まらない区間に、当てはめてみる動かし方。

        動かさないことと、動かし方の決まったほかの区間のものと、決まらない区間が続く所を 1 つの
        区間と見なして求めたもの。
        """
        stay = Fit((), pycolmap.Sim3d(), len(self.landmarks), 0)
        close = sum(stay.miss(landmark) <= CLOSE_M for landmark in self.landmarks)
        fits = [replace(stay, close=close), *(other.fit for other in self.sections if other.fit)]
        for run in self._runs_without_fit():
            for first, last in combinations(run, 2):
                if first <= section.number <= last:
                    fit = find_fit(self.landmarks, tuple(range(first, last + 1)))
                    if fit is not None:
                        fits.append(fit)
        return fits

    def unchecked(self, close_m: float) -> list[tuple[Section, ...]]:
        """正しい場所にあると確かめられていない区間を、続いたものごとにまとめる。"""
        groups = groupby(self.sections, key=lambda section: section.is_in_place(close_m))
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
    landmarks = []
    for image in images:
        if image.name not in reference.poses:
            continue
        shared = _count_shared(model, image)
        seen_in = [image_id for image_id in shared if image_id in section_of]
        if seen_in:
            seen_with = Counter()
            for image_id in seen_in:
                seen_with[section_of[image_id]] += shared[image_id]
            landmarks.append(
                Landmark(
                    name=image.name,
                    found=image.cam_from_world(),
                    known=reference.poses[image.name],
                    seen_with=seen_with,
                    photos=frozenset(model.image(image_id).name for image_id in seen_in),
                )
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
    return Walk(tuple(sections), tuple(landmarks))


def split_walk(steps: Sequence[tuple[float, np.ndarray]]) -> list[range]:
    """steps は、撮った順に並んだ、時刻（秒）と位置（m）。途切れずに続く範囲ごとに分ける。"""
    elapsed = np.diff([time_s for time_s, _ in steps])
    distances = np.linalg.norm(np.diff([center for _, center in steps], axis=0), axis=1)
    speeds = distances / elapsed
    starts = [0]
    for index, speed in enumerate(speeds):
        usual = np.median(speeds[max(index - AROUND, 0) : index + AROUND + 1])
        jumped = distances[index] > JUMP_M and speed > JUMP_TIMES * usual
        if jumped or elapsed[index] > GAP_S:
            starts.append(index + 1)
    return [range(start, stop) for start, stop in pairwise([*starts, len(steps)])]


def _count_shared(model: pycolmap.Reconstruction, image: pycolmap.Image) -> Counter[int]:
    """写真の番号ごとの、image に写っている点のうち、その写真にも写っているものの数。"""
    shared = Counter()
    for point in image.points2D:
        if point.has_point3D():
            track = model.point3D(point.point3D_id).track
            shared.update(element.image_id for element in track.elements)
    return shared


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
    if not _is_spread(known):
        return None

    scale, shift = _guess_scale_and_shift(found, known)
    close = np.zeros(len(found), bool)
    for _ in range(MAX_FITS):
        previous = close
        misses = np.linalg.norm(scale * found + shift - known, axis=1)
        close = misses <= CLOSE_M
        if np.count_nonzero(close) < MIN_CLOSE or not _is_spread(known[close]):
            return None
        if (close == previous).all():
            break
        scale, shift = _fit_scale_and_shift(found[close], known[close])
    transform = pycolmap.Sim3d(scale, pycolmap.Rotation3d(turn.as_quat()), shift)
    return Fit(sections, transform, len(mine), int(np.count_nonzero(close)))


def _is_spread(known: np.ndarray) -> bool:
    return np.ptp(known, axis=0).max() >= MIN_SPAN_M


def _guess_scale_and_shift(found: np.ndarray, known: np.ndarray) -> tuple[float, np.ndarray]:
    """間違った位置の目印が混ざっていても、引きずられにくい見当。"""
    first, second = np.triu_indices(len(known), k=1)
    spans = np.linalg.norm(known[first] - known[second], axis=1)
    found_spans = np.linalg.norm(found[first] - found[second], axis=1)
    far = spans >= MIN_SPAN_M
    scale = np.median(spans[far] / found_spans[far])
    return scale, np.median(known - scale * found, axis=0)


def _fit_scale_and_shift(found: np.ndarray, known: np.ndarray) -> tuple[float, np.ndarray]:
    """ずれの合計が一番小さくなる値。"""
    spread = found - found.mean(axis=0)
    scale = (spread * known).sum() / (spread**2).sum()
    return scale, known.mean(axis=0) - scale * found.mean(axis=0)
