"""窓やドアの名前が付いた物が、本物の窓やドアか。寸法は、その全体を測ったものか。

2 つは別々に決める。下半分にしか粒の無い窓は、本物の窓だが、寸法は窓の寸法ではない。
"""

from pathlib import Path
from typing import Literal

from pydantic import BaseModel, Field

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question
from scan_processing.scene.openings import MIN_SIZE_M

NAMES = {"window": "窓", "door": "ドア"}
WHOLE_SIZES_M = {
    "window": ((0.3, 3.0), (0.3, 2.5)),
    "door": ((0.6, 2.0), (1.7, 2.6)),
}
"""全体を測れた窓とドアの、幅と高さの範囲。"""


class OpeningToJudge(BaseModel, frozen=True):
    kind: Literal["window", "door"]
    width_m: float
    height_m: float
    depth_m: float
    sill_height_m: float | None
    """床から下端までの高さ。"""
    above_ground_m: float | None
    """外の地面から下端までの高さ。"""
    photo: str | None
    """一番よく写っている写真の名前。どの写真にも写っていなければ None。"""
    picture: str | None
    """その写真を、粒のある所に赤い枠を描いて、まわりごと切り取った画像。"""
    folder: Path = Field(exclude=True)
    """picture のあるフォルダー。置き場所を移しても、前の答えを使えるように、材料には数えない。"""


class OpeningVerdict(Answer):
    verdict: Literal["opening", "not_opening", "unsure"]
    """赤い枠の所に、窓かドアがあるか。一部にしか粒が無くても、あれば opening。"""
    coverage: Literal["whole", "part", "unsure"]
    """粒が、枠を含めた全体にあるか。"""


def _judge_by_rule(opening: OpeningToJudge) -> OpeningVerdict:
    width, height = opening.width_m, opening.height_m
    size = f"幅 {width:.2f} m、高さ {height:.2f} m"
    if min(width, height) < MIN_SIZE_M:
        reason = f"{size}で、{MIN_SIZE_M} m に満たない"
        return OpeningVerdict(verdict="not_opening", coverage="part", reason=reason)
    (narrow, wide), (low, high) = WHOLE_SIZES_M[opening.kind]
    usual = f"全体を測れたときの幅 {narrow}〜{wide} m、高さ {low}〜{high} m"
    if narrow <= width <= wide and low <= height <= high:
        return OpeningVerdict(verdict="opening", coverage="whole", reason=f"{size}で、{usual}の内")
    return OpeningVerdict(verdict="opening", coverage="part", reason=f"{size}で、{usual}の外")


def _ask(opening: OpeningToJudge) -> Question:
    name = NAMES[opening.kind]
    images, about_image = (), ""
    if opening.picture is not None:
        images = (opening.folder / opening.picture,)
        about_image = (
            f"画像は、この{name}が一番よく写っている写真を切り取ったものです。"
            "赤い枠は、名前の付いた粒のある範囲です。\n"
        )
    return Question(
        "家の中と外を撮った写真から、3D Gaussian Splatting のモデルを作り、画像の切り抜きのモデル"
        f"で、粒に物の名前を付けました。次の物には「{name}」の名前が付いています。{about_image}"
        "寸法は、名前の付いた粒の範囲を測ったものです。\n\n"
        f"{opening.model_dump_json(indent=1)}\n\n"
        "次の 2 つを、別々に答えてください。\n"
        "- verdict: そこに、この家の窓かドアがあれば opening、別の物なら not_opening、"
        "見分けられなければ unsure。粒が窓やドアの一部にしか無くても、あれば opening です。\n"
        "- coverage: 粒が、枠を含めた全体にあれば whole、ガラス 1 枚や下半分などの一部にしか"
        "無ければ part、見分けられなければ unsure。別の物のときは、その物について答えます。\n"
        "reason には、そう決めた理由を、1、2 文で書いてください。",
        images,
    )


OPENING_VALIDITY = DecisionPoint(
    name="opening_validity",
    title="本物の窓やドアか、全体を測れているか",
    answer_type=OpeningVerdict,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
)
