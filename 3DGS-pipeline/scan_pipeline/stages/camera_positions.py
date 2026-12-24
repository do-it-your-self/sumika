"""フェーズ 2: 写真を撮った位置と向きを求め、メートルの座標に合わせる。"""

import math
import shutil
from itertools import product
from pathlib import Path

from pydantic import NonNegativeInt, PositiveFloat, PositiveInt

from scan_pipeline.decision_points.alignment_acceptance import MIN_LANDMARKS
from scan_pipeline.errors import PipelineError
from scan_pipeline.locations import ScanInputs
from scan_pipeline.stages.photo_selection import CHOSEN, PHOTOS
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork
from scan_processing.cameras.alignment import (
    find_transform,
    measure_alignment,
    register_landmarks,
)
from scan_processing.cameras.matching import (
    Device,
    choose_pairs,
    count_matched_pairs,
    guess_camera,
    match_photos,
)
from scan_processing.cameras.reconstruction import solve_positions
from scan_processing.cameras.reference import (
    check_photos,
    choose_landmarks,
    load_reference,
)
from scan_processing.video.selection import read_frame_table

MATCHES = "matches"
"""写真どうしの対応。DATABASE と DEVICE を入れる。"""
RELATIVE_MODEL = "relative_model"
"""撮影位置のモデル。大きさと向きは、まだ決まっていない。"""
ALIGNED = "aligned"
"""メートルの座標に合わせた結果。DATABASE、MODEL、CHECK を入れる。"""
# 途中で止めると DATABASE のとなりにもファイルが残るので、フォルダーごと消せるようにする
DATABASE = "database.db"
DEVICE = "device.txt"
"""特徴点の計算に使った Device。"""
MODEL = "model"
"""撮影位置のモデル。目印にした基準の写真も入っている。"""
CHECK = "check.json"
"""目印のずれ。"""
CHECK_GPU = (
    "標準の設定では、写真の見比べに NVIDIA の GPU を使います。nvidia-smi で GPU が見えることと、"
    "ほかのソフトが GPU のメモリーを使い切っていないことを確かめてください。設定のファイルの "
    '[stages.colmap_match] に device = "cpu" と書くと、時間はかかりますが、GPU を使わずに計算します'
)
CHECK_LENS = (
    "写真どうしの対応が足りないと、位置を求められません。設定のファイルの [stages.colmap_match] の "
    "focal_ratio が、撮ったレンズに合っているかを確かめてください（標準の値は、広角向けです）"
)


class MatchParams(StageParams):
    focal_ratio: PositiveFloat = 0.42
    """計算を始めるときの焦点距離。写真の長い辺を 1 とする。

    スマートフォンの広角（0.5 倍）のレンズは 0.4 くらい、標準（1 倍）は 0.7 くらい。
    狭い部屋では広角で撮ることが多いので、標準の値は広角に合わせてある。
    """
    nearby: PositiveInt = 20
    """撮った順に、何枚先までの写真と見比べるか。"""
    revisit_every: PositiveInt = 9
    """歩いて戻ってきた場所を見つけるために、何枚ごとの写真を総当たりで見比べるか。"""
    device: Device = Device.GPU
    """写真の特徴点を探して見比べる計算を、GPU と CPU のどちらで行うか。

    COLMAP が GPU で使う SiftGPU は、教育・研究・非営利の目的に限って使える。CPU では SiftGPU を
    使わないが、時間がかかる。あとの工程で足す基準の写真も、ここで選んだほうで計算する。
    """


class SolveParams(StageParams):
    min_points: NonNegativeInt = 50
    """見えている 3D の点がこれより少ない写真は、位置を当てにしない。"""
    max_jump: PositiveFloat = 10
    """前後の写真から離れてよい距離。ふつうの写真の何倍までか。"""


class AlignParams(StageParams):
    landmark_every: PositiveInt = 20
    """基準のスキャンの何枚ごとに 1 枚を、目印にするか。"""
    photo_every: PositiveInt = 2
    """動画の写真の何枚ごとに 1 枚を、目印と見比べるか。"""
    close_m: PositiveFloat = 0.1
    """目印の位置のずれがこの距離（m）以内なら、重なったと見なす。"""


def read_device(cameras: Path) -> Device:
    return Device((cameras / MATCHES / DEVICE).read_text(encoding="utf-8"))


def compares_on_gpu(work: StageWork) -> bool:
    """基準の写真と見比べる計算で、GPU を使うか。"""
    return read_device(work.folders.cameras) is Device.GPU


def _match(work: StageWork[MatchParams]) -> str:
    frames = read_frame_table(work.folders.frames / CHOSEN)
    names = [frame.photo_name for frame in frames]
    photos = work.folders.frames / PHOTOS
    matches = work.folders.cameras / MATCHES
    matches.mkdir(exist_ok=True)
    device = work.params.device
    (matches / DEVICE).write_text(device, encoding="utf-8")
    camera = guess_camera(photos / names[0], work.params.focal_ratio)
    pairs = choose_pairs(names, work.params.nearby, work.params.revisit_every)
    database = matches / DATABASE
    match_photos(work.tools.colmap, database, photos, names, camera, pairs, device)
    found = count_matched_pairs(database)
    return f"{len(names)} 枚の写真の {len(pairs)} 組を見比べ、{found} 組で同じ点が見つかりました"


def _solve(work: StageWork[SolveParams]) -> str:
    frames = read_frame_table(work.folders.frames / CHOSEN)
    model = solve_positions(
        work.tools.colmap,
        work.folders.cameras / MATCHES / DATABASE,
        work.folders.frames / PHOTOS,
        {frame.photo_name: frame.time_s for frame in frames},
        work.folders.cameras / RELATIVE_MODEL,
        min_points=work.params.min_points,
        max_jump=work.params.max_jump,
    )
    return f"{len(frames)} 枚のうち {model.num_reg_images()} 枚の位置が求まりました"


def _align(work: StageWork[AlignParams]) -> str:
    cameras = work.folders.cameras
    reference = load_reference(work.inputs.reference)
    landmarks = choose_landmarks(reference, list(reference.poses), work.params.landmark_every)
    frames = read_frame_table(work.folders.frames / CHOSEN)
    names = [frame.photo_name for frame in frames[:: work.params.photo_every]]
    aligned = cameras / ALIGNED
    aligned.mkdir()
    shutil.copyfile(cameras / MATCHES / DATABASE, aligned / DATABASE)
    model = register_landmarks(
        work.tools.colmap,
        aligned / DATABASE,
        cameras / RELATIVE_MODEL,
        reference,
        list(product(landmarks, names)),
        aligned / MODEL,
        read_device(cameras),
    )
    model.transform(find_transform(model, reference, work.params.close_m))
    model.write(aligned / MODEL)
    check = measure_alignment(
        model,
        reference,
        {frame.photo_name: frame.time_s for frame in frames},
        landmarks_tried=len(landmarks),
        close_m=work.params.close_m,
    )
    (aligned / CHECK).write_text(check.model_dump_json(indent=2), encoding="utf-8")
    return (
        f"目印 {len(landmarks)} 枚のうち {check.landmarks} 枚の位置が求まり、"
        f"{check.close} 枚が {check.close_m} m 以内に重なりました"
        f"（ずれの中央値 {check.position_m.median} m・{check.rotation_deg.median} 度）"
    )


def _check_reference(inputs: ScanInputs, params: AlignParams) -> None:
    """基準のスキャンの写真がそろっていて、目印が足りる枚数になることを確かめる。"""
    reference = load_reference(inputs.reference)
    check_photos(reference)
    photos, every = len(reference.poses), params.landmark_every
    if math.ceil(photos / every) >= MIN_LANDMARKS:
        return
    if photos < MIN_LANDMARKS:
        raise PipelineError(
            f"基準のスキャンの写真が {photos} 枚しかありません。位置合わせを確かめるには、"
            f"{MIN_LANDMARKS} 枚以上が要ります"
        )
    # 位置の求まらない目印があっても足りるように、倍の枚数になる値を勧める
    enough = max(photos // (2 * MIN_LANDMARKS), 1)
    raise PipelineError(
        f"基準のスキャンの写真 {photos} 枚から、{every} 枚ごとに 1 枚を目印にすると、位置合わせを"
        f"確かめるのに要る {MIN_LANDMARKS} 枚に足りません。設定のファイルの "
        f"[stages.align_reference] に landmark_every = {enough} と書いてください"
    )


STAGES = (
    Stage(
        name="colmap_match",
        title="写真どうしの対応付け",
        folder="cameras",
        outputs=(MATCHES,),
        run=_match,
        params_type=MatchParams,
        tools=("colmap",),
        if_program_fails=CHECK_GPU,
        uses_gpu=lambda work: work.params.device is Device.GPU,
        resumable=True,
    ),
    Stage(
        name="colmap_map",
        title="撮影位置の計算",
        folder="cameras",
        outputs=(RELATIVE_MODEL,),
        run=_solve,
        params_type=SolveParams,
        tools=("colmap",),
        if_program_fails=CHECK_LENS,
        resumable=True,
    ),
    Stage(
        name="align_reference",
        title="家の座標への位置合わせ",
        folder="cameras",
        outputs=(ALIGNED,),
        run=_align,
        params_type=AlignParams,
        tools=("colmap",),
        inputs=("reference",),
        check_inputs=_check_reference,
        if_program_fails=CHECK_GPU,
        uses_gpu=compares_on_gpu,
    ),
)
