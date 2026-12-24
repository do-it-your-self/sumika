"""撮影位置のモデルを、基準のスキャンの座標（メートル）に合わせる。

基準のスキャンの写真を目印としてモデルに足し、分かっている位置に重なるように、モデル全体の
大きさ・向き・位置を変える。
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pycolmap
from pydantic import BaseModel

from scan_processing.cameras.colmap import run_colmap
from scan_processing.cameras.matching import Device, find_features, match_pairs
from scan_processing.cameras.reference import ReferenceScan
from scan_processing.errors import ProcessingError

MIN_LANDMARKS = 10
MAX_FITS = 10
SHOWN_WORST = 5


class Spread(BaseModel, frozen=True):
    """ずれの散らばり。"""

    median: float
    p90: float
    max: float


class Misfit(BaseModel, frozen=True):
    photo: str
    position_m: float
    rotation_deg: float


class AlignmentCheck(BaseModel, frozen=True):
    """目印の写真の求めた位置と向きが、分かっている位置と向きから、どれだけずれているか。"""

    photos: int
    """動画から選んだ写真の枚数。"""
    photos_placed: int
    """そのうち、位置が求まった枚数。"""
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
    run_colmap(
        colmap,
        "image_registrator",
        {
            "database_path": database,
            "input_path": model,
            "output_path": output,
            # 目印のカメラは分かっているので、合わせ直さない
            "Mapper.ba_refine_focal_length": 0,
            "Mapper.ba_refine_extra_params": 0,
        },
    )
    return pycolmap.Reconstruction(output)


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
    *,
    photos: int,
    landmarks_tried: int,
    close_m: float,
) -> AlignmentCheck:
    """model は、座標を合わせたあとのもの。"""
    misfits = [
        _measure_misfit(image, reference.poses[image.name])
        for image in _find_landmarks(model, reference)
    ]
    close = [misfit for misfit in misfits if misfit.position_m <= close_m]
    misfits.sort(key=lambda misfit: misfit.position_m, reverse=True)
    return AlignmentCheck(
        photos=photos,
        photos_placed=model.num_reg_images() - len(misfits),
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


def _summarize(values: Sequence[float]) -> Spread:
    median, p90, largest = np.percentile(values, [50, 90, 100]).round(4).tolist()
    return Spread(median=median, p90=p90, max=largest)
