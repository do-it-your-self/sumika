"""写真の窓やドアの切り抜きに、枠を含めた全体が入っているか。

入っていなければ、全体を囲む枠と、目印の点を答えてもらい、切り抜き直す。
"""

from pathlib import Path
from typing import Annotated, Literal

from pydantic import BaseModel, Field

from scan_pipeline.decision_points.opening_validity import NAMES
from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question

MAX_POINTS = 6
type Box = Annotated[tuple[int, ...], Field(min_length=4, max_length=4)]
type Point = Annotated[tuple[int, ...], Field(min_length=2, max_length=2)]
type Points = Annotated[tuple[Point, ...], Field(max_length=MAX_POINTS)]


class MaskToReview(BaseModel, frozen=True):
    """位置は、picture の画素で、左上から右と下に数える。"""

    kind: Literal["window", "door"]
    photo: str
    """切り取る前の写真の名前。"""
    picture: str
    """写真を切り取り、切り抜いた所に緑を重ね、box を赤い枠で描いた画像。"""
    width: int
    height: int
    box: Box
    """切り抜くときに指した枠。左、上、右、下。"""
    include: tuple[Point, ...]
    """窓やドアの中だと指した点。"""
    exclude: tuple[Point, ...]
    """窓やドアの外だと指した点。"""
    found: bool
    """切り抜けた所があるか。"""
    folder: Path = Field(exclude=True)
    """picture のあるフォルダー。置き場所を移しても、前の答えを使えるように、材料には数えない。"""


class MaskVerdict(Answer):
    whole: bool
    """緑の所が、枠を含めた全体と、ほぼ同じか。"""
    box: Box | None = None
    """whole が false のとき、全体を囲む枠。"""
    include: Points = ()
    """切り抜き直すときに指す、窓やドアの中の点。"""
    exclude: Points = ()
    """切り抜き直すときに指す、窓やドアの外の点。"""


def _judge_by_rule(mask: MaskToReview) -> MaskVerdict:
    reason = "全体が入っているかは、画像を見ないと分からない"
    return MaskVerdict(whole=False, box=mask.box, reason=reason)


def _find_fault(mask: MaskToReview, answer: MaskVerdict) -> str | None:
    if answer.whole:
        if not mask.found:
            return "切り抜けた所が無いので、whole を true にはできません"
        return None
    if answer.box is None:
        return "whole が false のときは、全体を囲む枠の box が要ります"
    left, top, right, bottom = answer.box
    if left >= right or top >= bottom:
        return "box は、左、上、右、下の順に書いてください"
    corners = ((left, top), (right, bottom))
    for x, y in (*corners, *answer.include, *answer.exclude):
        if not (0 <= x < mask.width and 0 <= y < mask.height):
            return f"({x}, {y}) が、横 {mask.width}、縦 {mask.height} の画像の外にあります"
    return None


def _ask(mask: MaskToReview) -> Question:
    name = NAMES[mask.kind]
    return Question(
        f"画像は、家の写真を{name}のまわりで切り取ったものです。赤い枠で指した{name}を、画像の"
        "切り抜きのモデルで切り抜き、切り抜いた所に緑を重ねました。この切り抜きから、"
        f"{name}の幅と高さを測ります。\n\n"
        f"{mask.model_dump_json(indent=1)}\n\n"
        f"- whole: 緑の所が、枠を含めた{name}の全体とほぼ同じなら true。ガラス 1 枚だけ、"
        "下半分だけのように足りないときや、壁やカーテンにはみ出しているときは false。"
        f"物に隠れている所や、写真からはみ出している所は、足りないとは数えません。\n"
        f"- box: false のとき、{name}の、枠を含めた全体を囲む枠。左、上、右、下の順。\n"
        f"- include と exclude: false のとき、切り抜き直すための目印の点。{name}の中の点と、"
        f"外の点を、それぞれ {MAX_POINTS} つまで。要らなければ空。\n"
        f"位置は、横 {mask.width}、縦 {mask.height} の画像の画素の数で、左上から右と下に数えて"
        "ください。\n"
        "reason には、そう決めた理由を、1、2 文で書いてください。",
        (mask.folder / mask.picture,),
    )


MASK_REVIEW = DecisionPoint(
    name="mask_review",
    title="写真の切り抜きに、窓やドアの全体が入っているか",
    answer_type=MaskVerdict,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
    find_fault=_find_fault,
)
