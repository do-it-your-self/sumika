"""フェーズ 3 の終わり: 学習した Splat を、ブラウザーで読む形にする。"""

from typing import Self

from pydantic import BaseModel, ConfigDict, model_validator

from scan_pipeline.workflow.stage import Stage, StageParams, StageWork, always
from scan_processing.splats.ply import count_splats
from scan_processing.splats.web import make_web_splat, read_back
from scan_processing.training.brush import SPLAT

WEB_SPLAT = "out/splat/splat.sog"
"""ブラウザーで読む Splat。作ったあとは書き直さない。物の名前が、粒の並び順に対応する。"""
WEB_SPLATS = "web_splats.ply"
"""WEB_SPLAT から読み戻した粒。"""
CHECK_BOX = (
    "「No Gaussians to write」と出ていれば、設定のファイルの [stages.web_build] の box に、粒が "
    "1 つも入っていません。box は、y が上を向く座標で書いてください"
)


class Box(BaseModel):
    """一番小さい角と、一番大きい角の、x、y、z。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    min: tuple[float, float, float]
    max: tuple[float, float, float]

    @model_validator(mode="after")
    def _require_order(self) -> Self:
        if any(low >= high for low, high in zip(self.min, self.max, strict=True)):
            raise ValueError("x、y、z のどれも、min を max より小さくしてください")
        return self


class WebSplatParams(StageParams):
    box: Box | None = None
    """残す範囲。ブラウザーの座標（y が上）で書く。省くと、全部の粒を残す。"""


def _make_web_splat(work: StageWork[WebSplatParams]) -> str:
    version = work.folders.version
    web_splat = version / WEB_SPLAT
    web_splat.parent.mkdir(parents=True, exist_ok=True)
    corners = None
    if work.params.box is not None:
        corners = (work.params.box.min, work.params.box.max)
    make_web_splat(work.tools.splat_transform, work.folders.training / SPLAT, corners, web_splat)
    read_back(work.tools.splat_transform, web_splat, version / WEB_SPLATS)
    megabytes = web_splat.stat().st_size / 1_000_000
    return (
        f"粒 {count_splats(version / WEB_SPLATS)} 個の、{megabytes:.1f} MB のファイルになりました"
    )


STAGES = (
    Stage(
        name="web_build",
        title="Web 用の Splat の作成",
        folder="version",
        outputs=(WEB_SPLAT, WEB_SPLATS),
        run=_make_web_splat,
        params_type=WebSplatParams,
        tools=("splat_transform",),
        if_program_fails=CHECK_BOX,
        # .sog の圧縮に GPU を使う
        uses_gpu=always,
    ),
)
