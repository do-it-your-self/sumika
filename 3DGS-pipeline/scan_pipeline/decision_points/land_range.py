"""どこまでを、この家の敷地とみなすか。境目は写真から分からないので、人が決める。"""

from typing import Annotated

from pydantic import AllowInfNan, BaseModel

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge

type Metres = Annotated[float, AllowInfNan(False)]


class LandToDraw(BaseModel, frozen=True):
    reference: str
    """基準のスキャンの撮影位置を見分ける値。

    範囲は家の座標で書くので、これが同じなら、学習し直した Splat にも同じ答えを使える。
    """


class LandRange(Answer):
    corners: list[tuple[Metres, Metres]]
    """敷地の角を順に。ブラウザーの座標の x と z（m）。空なら、全部を敷地とみなす。"""


def _find_fault(_land: LandToDraw, answer: LandRange) -> str | None:
    if len(answer.corners) in (1, 2):
        return "corners は、3 つ以上にしてください。範囲を決めないときは、空にします"
    return None


LAND_RANGE = DecisionPoint(
    name="land_range",
    title="敷地の範囲",
    answer_type=LandRange,
    default_judge=Judge.HUMAN,
    find_fault=_find_fault,
    has_page=True,
)
