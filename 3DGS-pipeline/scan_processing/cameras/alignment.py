"""撮影位置のモデルを、基準のスキャンの座標（メートル）に合わせる。

基準のスキャンの写真を目印としてモデルに足し、分かっている位置に重なるように、モデル全体の
大きさ・向き・位置を変える。
"""

from collections import Counter
from collections.abc import Collection, Mapping, Sequence
from itertools import groupby
from pathlib import Path
from typing import Annotated

import numpy as np
import pycolmap
from pydantic import AfterValidator, BaseModel

from scan_processing.cameras.colmap import register_photos
from scan_processing.cameras.matching import Device, find_features, match_pairs
from scan_processing.cameras.reference import ReferenceScan
from scan_processing.cameras.sections import Landmark, Section, find_walk
from scan_processing.errors import ProcessingError

MIN_LANDMARKS = 10
MAX_FITS = 10
SHOWN_WORST = 5

Seconds = Annotated[float, AfterValidator(lambda seconds: round(seconds, 2))]


class Spread(BaseModel, frozen=True):
    """ずれの散らばり。"""

    median: float
    p90: float
    max: float


class Misfit(BaseModel, frozen=True):
    photo: str
    position_m: float
    rotation_deg: float


class Stretch(BaseModel, frozen=True):
    """動画のひと続き。"""

    start_s: Seconds
    end_s: Seconds
    photos: int


class SectionCheck(Stretch, frozen=True):
    """途切れずに続く道筋の 1 つが、丸ごと、正しい場所からどれだけずれているか。"""

    in_place: bool
    """正しい場所から close_m 以内にあると、分かったか。"""
    off_m: float | None
    """この区間を写した目印が足りず、分からなければ None。"""
    turn_deg: float | None


class AlignmentCheck(BaseModel, frozen=True):
    """撮影位置が、位置と向きの分かっている目印の写真に、どれだけ合っているか。"""

    photos: int
    """動画から選んだ写真の枚数。"""
    photos_placed: int
    """そのうち、位置が求まった枚数。"""
    unplaced: list[Stretch]
    """位置の求まらない写真が続く所。撮った順に並ぶ。"""
    sections: list[SectionCheck]
    """歩いた道筋の区間。撮った順に並ぶ。"""
    photos_checked: int
    """目印と同じ点を写した、動画の写真の枚数。"""
    photos_doubtful: int
    """そのうち、同じ点を写した目印に、close_m より外れたもののほうが多い枚数。"""
    landmarks_tried: int
    """目印にした、基準のスキャンの写真の枚数。"""
    landmarks: int
    """そのうち、位置が求まった枚数。"""
    close: int
    """そのうち、位置のずれが close_m 以内の枚数。座標は、この写真に合わせてある。"""
    close_m: float
    position_m_of_close: Spread
    rotation_deg_of_close: Spread
    position_m: Spread
    """離れた写真も含めた、全部の目印のずれ。"""
    rotation_deg: Spread
    worst: list[Misfit]


def register_landmarks(
    colmap: str,
    database: Path,
    model: Path,
    reference: ReferenceScan,
    pairs: Sequence[tuple[str, str]],
    output: Path,
    device: Device,
) -> pycolmap.Reconstruction:
    """目印をモデルに足して output に書く。もとからある写真の位置は動かさない。

    pairs は、同じ点を探す、目印と動画の写真の組。device は、動画の写真に使ったものにする。GPU と
    CPU では、同じ点の特徴が少し違う。
    """
    landmarks = sorted({landmark for landmark, _ in pairs})
    find_features(colmap, database, reference.folder, landmarks, reference.camera, device)
    match_pairs(colmap, database, pairs, device)
    output.mkdir()
    return register_photos(colmap, database, model, output)


def count_landmarks(database: Path, reference: ReferenceScan) -> int:
    """database に足した目印の枚数。位置の求まらなかったものも数える。"""
    with pycolmap.Database.open(database) as opened:
        return sum(image.name in reference.poses for image in opened.read_all_images())


def find_transform(
    model: pycolmap.Reconstruction, reference: ReferenceScan, close_m: float
) -> pycolmap.Sim3d:
    """モデルの座標を、基準のスキャンの座標に変える、大きさ・向き・位置を求める。

    間違った場所に置かれた写真に引きずられないように、できるだけ多くの目印が close_m 以内に
    重なる答えを探し、重なった目印だけを使って、ずれが一番小さくなるように合わせ直す。
    """
    landmarks = _find_landmarks(model, reference)
    if len(landmarks) < MIN_LANDMARKS:
        raise ProcessingError(
            f"目印の写真は {len(landmarks)} 枚しか位置が求まらず、座標を合わせられません"
            f"（{MIN_LANDMARKS} 枚以上が要ります）"
        )
    found = np.array([image.projection_center() for image in landmarks])
    known = np.array([reference.poses[image.name].tgt_origin_in_src() for image in landmarks])
    close = np.zeros(len(landmarks), bool)
    options = pycolmap.RANSACOptions(max_error=close_m, random_seed=0)
    rough_fit = pycolmap.estimate_sim3d_robust(found, known, options)
    if rough_fit is not None:
        close = rough_fit["inlier_mask"]
    for _ in range(MAX_FITS):
        if close.sum() < MIN_LANDMARKS:
            raise ProcessingError(
                f"目印の写真を {MIN_LANDMARKS} 枚以上、分かっている位置から {close_m} m 以内に"
                "重ねられる、大きさと向きがありません"
            )
        transform = pycolmap.estimate_sim3d(found[close], known[close])
        previous = close
        close = np.linalg.norm(transform * found - known, axis=1) <= close_m
        if (close == previous).all():
            break
    return transform


def measure_alignment(
    model: pycolmap.Reconstruction,
    reference: ReferenceScan,
    times: Mapping[str, float],
    *,
    landmarks_tried: int,
    close_m: float,
) -> AlignmentCheck:
    """model は、座標を合わせたあとのもの。times は、動画の写真の名前ごとの撮った時刻（秒）。"""
    misfits = [
        _measure_misfit(image, reference.poses[image.name])
        for image in _find_landmarks(model, reference)
    ]
    close = [misfit for misfit in misfits if misfit.position_m <= close_m]
    misfits.sort(key=lambda misfit: misfit.position_m, reverse=True)
    walk = find_walk(model, times, reference)
    placed = {name for section in walk.sections for name in section.photos}
    votes = _count_votes(walk.landmarks, {misfit.photo for misfit in close})
    return AlignmentCheck(
        photos=len(times),
        photos_placed=len(placed),
        unplaced=_find_unplaced(times, placed),
        sections=[_check_section(section, close_m) for section in walk.sections],
        photos_checked=len(votes),
        photos_doubtful=sum(vote < 0 for vote in votes.values()),
        landmarks_tried=landmarks_tried,
        landmarks=len(misfits),
        close=len(close),
        close_m=close_m,
        position_m_of_close=_summarize([misfit.position_m for misfit in close]),
        rotation_deg_of_close=_summarize([misfit.rotation_deg for misfit in close]),
        position_m=_summarize([misfit.position_m for misfit in misfits]),
        rotation_deg=_summarize([misfit.rotation_deg for misfit in misfits]),
        worst=misfits[:SHOWN_WORST],
    )


def _find_landmarks(
    model: pycolmap.Reconstruction, reference: ReferenceScan
) -> list[pycolmap.Image]:
    images = [model.image(image_id) for image_id in model.reg_image_ids()]
    return [image for image in images if image.name in reference.poses]


def _measure_misfit(image: pycolmap.Image, known: pycolmap.Rigid3d) -> Misfit:
    distance = np.linalg.norm(image.projection_center() - known.tgt_origin_in_src())
    angle = np.degrees(image.cam_from_world().rotation.angle_to(known.rotation))
    return Misfit(
        photo=image.name, position_m=round(float(distance), 4), rotation_deg=round(float(angle), 3)
    )


def _count_votes(landmarks: Sequence[Landmark], close: Collection[str]) -> Counter[str]:
    """動画の写真ごとに、同じ点を写した目印のうち、重なったものから、外れたものを引いた数。

    目印のほうが間違った場所に置かれることもあるので、1 枚の目印だけでは決めない。
    """
    votes = Counter()
    for landmark in landmarks:
        if landmark.name in close:
            votes.update(landmark.photos)
        else:
            votes.subtract(landmark.photos)
    return votes


def _find_unplaced(times: Mapping[str, float], placed: Collection[str]) -> list[Stretch]:
    in_order = sorted(times, key=times.get)
    stretches = []
    for is_placed, group in groupby(in_order, key=lambda name: name in placed):
        if not is_placed:
            names = list(group)
            stretches.append(
                Stretch(start_s=times[names[0]], end_s=times[names[-1]], photos=len(names))
            )
    return stretches


def _check_section(section: Section, close_m: float) -> SectionCheck:
    off_m, turn_deg = None, None
    if section.fit is not None:
        off_m, turn_deg = round(section.moves_m, 4), round(section.fit.turn_deg, 3)
    return SectionCheck(
        start_s=section.start_s,
        end_s=section.end_s,
        photos=len(section.photos),
        in_place=section.is_in_place(close_m),
        off_m=off_m,
        turn_deg=turn_deg,
    )


def _summarize(values: Sequence[float]) -> Spread:
    median, p90, largest = np.percentile(values, [50, 90, 100]).round(4).tolist()
    return Spread(median=median, p90=p90, max=largest)
