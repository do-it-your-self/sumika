"""フェーズ 2 の終わり: 撮影位置を受け入れるかを決め、学習に使う写真の一式を作る。"""

from pydantic import Field

from scan_pipeline.decision_points.alignment_acceptance import ALIGNMENT_ACCEPTANCE
from scan_pipeline.decisions.desk import mark_material
from scan_pipeline.errors import NeedsPerson
from scan_pipeline.stages.camera_positions import MODEL
from scan_pipeline.stages.photo_selection import CHOSEN, PHOTOS
from scan_pipeline.stages.position_repair import LEFT_OUT, find_positions, read_check
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork
from scan_processing.cameras.colmap import write_list
from scan_processing.cameras.photo_set import choose_held_out, pick_photos, undistort_photos
from scan_processing.video.selection import read_frame_table, write_frame_table

PHOTO_SET = "photos"
"""ゆがみを取った写真と撮影位置の一式。"""
TRAINING_SET = "training_photos"
"""PHOTO_SET から、採点用の写真を除いたもの。"""
HELD_OUT = "held_out.txt"
"""採点用の写真の名前。"""


class PhotoSetParams(StageParams):
    quality: int = Field(default=95, ge=1, le=100)
    """ゆがみを取った写真の、JPEG の品質。"""


def _accept(work: StageWork[StageParams]) -> str:
    check = read_check(find_positions(work.folders.cameras))
    answer = work.desk.decide(ALIGNMENT_ACCEPTANCE, check)
    if not answer.accept:
        name = ALIGNMENT_ACCEPTANCE.name
        raise NeedsPerson(
            "撮影位置が基準のスキャンに合っていると確かめられないので、先へ進めません。\n"
            f"理由: {answer.reason}\n"
            f'このまま進めてよければ、設定のファイルの [judges] に {name} = "human" を、'
            f'[answers.{name}] に material = "{mark_material(check)}" と accept = true と reason を'
            "書いて、もう一度流してください。やり直すときは、[stages.align_reference] の "
            "landmark_every を小さくして目印を増やすか、[stages.repair_register] や "
            "[stages.repair_move] の設定を変え、変えた工程の名前を --rerun-from に付けて流して"
            "ください"
        )
    return f"撮影位置を受け入れました: {answer.reason}"


def _make_photo_set(work: StageWork[PhotoSetParams]) -> str:
    cameras = work.folders.cameras
    frames = read_frame_table(work.folders.frames / CHOSEN)
    left_out = (cameras / LEFT_OUT).read_text(encoding="utf-8").split()
    placed = undistort_photos(
        work.tools.colmap,
        find_positions(cameras) / MODEL,
        work.folders.frames / PHOTOS,
        {frame.photo_name for frame in frames} - {*left_out},
        cameras / PHOTO_SET,
        work.params.quality,
    )
    write_frame_table(
        cameras / PHOTO_SET / CHOSEN, [frame for frame in frames if frame.photo_name in placed]
    )
    held_out = {frame.photo_name for frame in choose_held_out(frames, placed)}
    write_list(cameras / HELD_OUT, sorted(held_out))
    pick_photos(cameras / PHOTO_SET, placed - held_out, cameras / TRAINING_SET)
    return f"{len(placed)} 枚のゆがみを取り、{len(held_out)} 枚を採点用に分けました"


STAGES = (
    Stage(
        name="alignment_gate",
        title="位置合わせの確認",
        folder="cameras",
        outputs=(),
        run=_accept,
        params_type=StageParams,
        decisions=(ALIGNMENT_ACCEPTANCE,),
    ),
    Stage(
        name="prep_dataset",
        title="学習用データの準備",
        folder="cameras",
        outputs=(PHOTO_SET, TRAINING_SET, HELD_OUT),
        run=_make_photo_set,
        params_type=PhotoSetParams,
        tools=("colmap",),
    ),
)
