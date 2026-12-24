"""フェーズ 3: 写真から Splat を学習する。

1 回目の結果を人の目の高さから描き、崩れを直した画面を足して、2 回目を始めから学習する。
"""

import os
from pathlib import Path

import numpy as np
import pycolmap
from pydantic import Field, PositiveFloat, PositiveInt

from scan_pipeline.decision_points.round_choice import ROUND_CHOICE, RoundScores
from scan_pipeline.decision_points.training_budget import (
    TRAINING_BUDGET_1,
    TRAINING_BUDGET_2,
    TrainingPhotos,
)
from scan_pipeline.decisions.point import DecisionPoint
from scan_pipeline.stages.photo_set import HELD_OUT, PHOTO_SET, TRAINING_SET
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork, always
from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.cameras.reference import load_reference
from scan_processing.training.brush import SPLAT, TrainingPlan, train_splat
from scan_processing.training.exposure import measure_gains, read_gains, write_gains
from scan_processing.training.eye_views import EyeViewPlan, draw_views, place_eye_views
from scan_processing.training.restoration import PICTURE_SIZE, restore_pictures
from scan_processing.training.scoring import score_splat
from scan_processing.training.second_set import choose_sharp, make_second_set

ROUND_1 = "round_1"
"""1 回目の学習の結果。SPLAT が入る。"""
GAINS = "gains.csv"
"""写真ごとの明るさが、1 回目の Splat の何倍か。"""
EYE_VIEWS = "eye_views"
"""1 回目の Splat を目の高さから描いた画面と、その視点の一式。"""
RESTORED = "restored_views"
"""EYE_VIEWS の画面の崩れを直したもの。"""
SECOND_SET = "second_photos"
"""2 回目の学習に使う、写真と画面の一式。"""
ROUND_2 = "round_2"
"""2 回目の学習の結果。SPLAT が入る。"""
SCORES = "scores.json"
"""2 つの回の点数。"""

CHECK_GPU = (
    "nvidia-smi で GPU が見えることと、ほかのソフトが GPU のメモリーを使い切っていないことを"
    "確かめてください"
)
CHECK_SPLATS = (
    f"{CHECK_GPU}。それでもメモリーが足りなければ、設定のファイルの max_splats を小さくしてください"
)
CHECK_CONTAINER = (
    f"{CHECK_GPU}。どちらも問題が無ければ、Docker のコンテナから GPU が見えるかを確かめてください"
)


class TrainParams(StageParams):
    uses_per_photo: PositiveFloat = 32
    """写真 1 枚を何回使うか。千枚ほどの写真を 3 万回で学習して、くっきり仕上がった割合。"""
    max_splats: PositiveInt = 3_000_000
    """粒の数の上限。8 GB の GPU で学習できた数。"""
    sh_degree: int = Field(default=1, ge=0, le=3)
    """見る向きによる色の変わり方を、どれだけ細かく表すか。0 なら、どこから見ても同じ色。"""


class SecondTrainParams(TrainParams):
    uses_per_photo: PositiveFloat = 16
    """写真や画面 1 枚を何回使うか。合わせて 2 千枚ほどを 3 万回で学習して、仕上がった割合。"""


class EyeViewParams(StageParams):
    places: PositiveInt = 200
    """基準のスキャンの道筋を、何か所に分けて描くか。"""
    turns_deg: tuple[float, ...] = (0, 60, -60)
    """1 か所ごとの、歩いていた向きからの角度。右回りが正。"""
    eye_height_m: PositiveFloat = 1.5
    """足元から目までの高さ。"""
    focal_ratio: PositiveFloat = 0.5
    """焦点距離。画面の幅を 1 とする。0.5 なら、横に 90 度の範囲が写る。"""


class SecondSetParams(StageParams):
    max_blur: float = Field(default=0.46, ge=0, le=1)
    """これよりぼやけた画面は、うまく直せなかったと見て使わない。"""
    repeats: PositiveInt = 2
    """直した画面 1 枚を、写真の何倍の回数、学習に使うか。"""
    quality: int = Field(default=95, ge=1, le=100)
    """JPEG の品質。"""


def _train_first(work: StageWork[TrainParams]) -> str:
    return _train(work, TRAINING_BUDGET_1, work.folders.cameras / TRAINING_SET, ROUND_1)


def _train_second(work: StageWork[TrainParams]) -> str:
    return _train(work, TRAINING_BUDGET_2, work.folders.training / SECOND_SET, ROUND_2)


def _train(work: StageWork[TrainParams], point: DecisionPoint, photo_set: Path, output: str) -> str:
    photos = TrainingPhotos(
        photos=_count_files(photo_set / IMAGES),
        uses_per_photo=work.params.uses_per_photo,
        max_splats=work.params.max_splats,
    )
    budget = work.desk.decide(point, photos)
    plan = TrainingPlan(
        steps=budget.steps,
        growth_steps=budget.growth_steps,
        max_splats=budget.max_splats,
        sh_degree=work.params.sh_degree,
    )
    splats = train_splat(work.tools.brush, photo_set, plan, work.folders.training / output)
    return f"{photos.photos} 枚の写真で {plan.steps} 回学習し、粒は {splats} 個になりました"


def _draw_eye_views(work: StageWork[EyeViewParams]) -> str:
    training = work.folders.training
    photo_set = work.folders.cameras / PHOTO_SET
    python, splat = work.tools.rendering_python, training / ROUND_1 / SPLAT
    gains = dict(measure_gains(python, splat, photo_set))
    write_gains(training / GAINS, gains)

    points = pycolmap.Reconstruction(photo_set / MODEL).points3D.values()
    width, height = PICTURE_SIZE
    views = place_eye_views(
        [*load_reference(work.inputs.reference).poses.values()],
        np.array([point.xyz for point in points]),
        EyeViewPlan(width=width, height=height, **work.params.model_dump()),
    )
    draw_views(python, splat, views, training / EYE_VIEWS)
    brightness = [gain.mean() for gain in gains.values()]
    return (
        f"{len(gains)} 枚の写真の明るさは、Splat の {min(brightness):.2f} 倍から "
        f"{max(brightness):.2f} 倍でした。目の高さの画面を {views.num_images()} 枚描きました"
    )


def _restore(work: StageWork[StageParams]) -> str:
    training = work.folders.training
    restore_pictures(work.tools.fixer, training / EYE_VIEWS / IMAGES, training / RESTORED)
    return f"{_count_files(training / RESTORED)} 枚の画面の崩れを直しました"


def _make_second_set(work: StageWork[SecondSetParams]) -> str:
    training = work.folders.training
    photo_set = work.folders.cameras / TRAINING_SET
    sharp = choose_sharp(training / RESTORED, work.params.max_blur)
    make_second_set(
        photo_set,
        read_gains(training / GAINS),
        pycolmap.Reconstruction(training / EYE_VIEWS / MODEL),
        sharp,
        training / SECOND_SET,
        repeats=work.params.repeats,
        quality=work.params.quality,
    )
    return (
        f"明るさをそろえた {_count_files(photo_set / IMAGES)} 枚の写真に、直した画面 "
        f"{_count_files(training / RESTORED)} 枚のうち、くっきりした {len(sharp)} 枚を "
        f"{work.params.repeats} 枚ずつ足しました"
    )


def _score(work: StageWork[StageParams]) -> str:
    cameras, training = work.folders.cameras, work.folders.training
    names = (cameras / HELD_OUT).read_text(encoding="utf-8").split()
    gains = read_gains(training / GAINS)
    first, second = (
        score_splat(
            work.tools.rendering_python, training / splat, cameras / PHOTO_SET, names, gains
        )
        for splat in (f"{ROUND_1}/{SPLAT}", f"{ROUND_2}/{SPLAT}")
    )
    scores = RoundScores(first=first, second=second)
    (training / SCORES).write_text(scores.model_dump_json(indent=2), encoding="utf-8")
    return (
        f"採点用の {len(names)} 枚の写真と比べ、明るさの差をならした PSNR は、"
        f"1 回目が {first.matched_psnr_db:.2f} dB、2 回目が {second.matched_psnr_db:.2f} dB でした"
    )


def _choose_round(work: StageWork[StageParams]) -> str:
    training = work.folders.training
    scores = RoundScores.model_validate_json((training / SCORES).read_text(encoding="utf-8"))
    answer = work.desk.decide(ROUND_CHOICE, scores)
    folder, title = {"first": (ROUND_1, "1 回目"), "second": (ROUND_2, "2 回目")}[answer.use]
    os.link(training / folder / SPLAT, training / SPLAT)
    return f"{title}の学習の結果を使います: {answer.reason}"


def _count_files(folder: Path) -> int:
    return len(list(folder.iterdir()))


STAGES = (
    Stage(
        name="train_r1",
        title="1 回目の学習",
        folder="training",
        outputs=(ROUND_1,),
        run=_train_first,
        params_type=TrainParams,
        tools=("brush",),
        if_program_fails=CHECK_SPLATS,
        decisions=(TRAINING_BUDGET_1,),
        uses_gpu=always,
        resumable=True,
    ),
    Stage(
        name="eye_views",
        title="目の高さの画面の描画",
        folder="training",
        outputs=(GAINS, EYE_VIEWS),
        run=_draw_eye_views,
        params_type=EyeViewParams,
        tools=("rendering_python",),
        if_program_fails=CHECK_GPU,
        inputs=("reference",),
        uses_gpu=always,
    ),
    Stage(
        name="fixer",
        title="描いた画面の修復",
        folder="training",
        outputs=(RESTORED,),
        run=_restore,
        params_type=StageParams,
        tools=("fixer",),
        if_program_fails=CHECK_CONTAINER,
        uses_gpu=always,
    ),
    Stage(
        name="dataset_r2",
        title="2 回目の学習用データの作成",
        folder="training",
        outputs=(SECOND_SET,),
        run=_make_second_set,
        params_type=SecondSetParams,
    ),
    Stage(
        name="train_r2",
        title="2 回目の学習",
        folder="training",
        outputs=(ROUND_2,),
        run=_train_second,
        params_type=SecondTrainParams,
        tools=("brush",),
        if_program_fails=CHECK_SPLATS,
        decisions=(TRAINING_BUDGET_2,),
        uses_gpu=always,
        resumable=True,
    ),
    Stage(
        name="evaluate",
        title="2 つの回の採点",
        folder="training",
        outputs=(SCORES,),
        run=_score,
        params_type=StageParams,
        tools=("rendering_python",),
        if_program_fails=CHECK_GPU,
        uses_gpu=always,
    ),
    Stage(
        name="round_choice",
        title="使う回の選択",
        folder="training",
        outputs=(SPLAT,),
        run=_choose_round,
        params_type=StageParams,
        decisions=(ROUND_CHOICE,),
    ),
)
