"""フェーズ 1: 動画から、使う写真を選ぶ。"""

from pydantic import Field, PositiveInt

from scan_pipeline.errors import PipelineError
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork
from scan_processing.images.blur import LONG_SIDE
from scan_processing.images.jpeg import write_jpeg
from scan_processing.video.decoding import decode_all_gray, decode_chosen
from scan_processing.video.frames import list_frames
from scan_processing.video.selection import (
    choose_sharpest,
    read_frame_table,
    score_frames,
    write_frame_table,
)

SCORES = "scores.csv"
CHOSEN = "frames.csv"
PHOTOS = "photos"


class ScoreParams(StageParams):
    long_side: PositiveInt = LONG_SIDE
    """点数を付けるときに縮める、画像の長い辺（画素）。"""


class ExtractParams(StageParams):
    every: PositiveInt = 40
    """何フレームごとに 1 枚を選ぶか。"""
    long_side: PositiveInt = 1920
    """写真の長い辺（画素）。"""
    quality: int = Field(default=95, ge=1, le=100)
    """JPEG の品質。"""


def _score(work: StageWork[ScoreParams]) -> str:
    video = work.inputs.video
    frames = list_frames(work.tools.ffprobe, video)
    pictures = decode_all_gray(work.tools.ffmpeg, video, work.params.long_side)
    scored = score_frames(frames, pictures)
    if not scored:
        raise PipelineError(f"{video.name} に、使えるフレームがありません")
    write_frame_table(work.folders.frames / SCORES, scored)
    broken = sum(not frame.usable for frame in frames)
    return (
        f"{len(frames)} フレームのうち、{len(scored)} フレームが使えます（データが壊れているもの "
        f"{broken}、復号できなかったもの {len(frames) - broken - len(scored)}）"
    )


def _extract(work: StageWork[ExtractParams]) -> str:
    folder = work.folders.frames
    chosen = choose_sharpest(read_frame_table(folder / SCORES), work.params.every)
    photos = folder / PHOTOS
    photos.mkdir()
    pictures = decode_chosen(
        work.tools.ffmpeg,
        work.inputs.video,
        [(frame.pts, frame.time_s) for frame in chosen],
        work.params.long_side,
    )
    for frame, (_, picture) in zip(chosen, pictures, strict=True):
        write_jpeg(photos / frame.photo_name, picture, work.params.quality)
    write_frame_table(folder / CHOSEN, chosen)
    return f"{len(chosen)} 枚の写真を選びました"


STAGES = (
    Stage(
        name="frames_score",
        title="ぼやけの採点",
        folder="frames",
        outputs=(SCORES,),
        run=_score,
        params_type=ScoreParams,
        tools=("ffmpeg", "ffprobe"),
        inputs=("video",),
    ),
    Stage(
        name="frames_extract",
        title="写真の選別",
        folder="frames",
        outputs=(PHOTOS, CHOSEN),
        run=_extract,
        params_type=ExtractParams,
        tools=("ffmpeg",),
        inputs=("video",),
    ),
)
