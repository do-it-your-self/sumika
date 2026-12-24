"""切り抜きの付けた名前が、合っている物はどれか。"""

from pydantic import BaseModel

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge


class ObjectToReview(BaseModel, frozen=True):
    id: int
    label: str
    splats: int
    """粒の数。物に分け直すと番号も変わるので、違う物の答えを使わないように、材料に入れる。"""


class ObjectsToReview(BaseModel, frozen=True):
    objects: list[ObjectToReview]


class RightObjects(Answer):
    keep: list[int]
    """名前が合っている物の番号。ほかの物は、名前を外す。"""


def _find_fault(shown: ObjectsToReview, answer: RightObjects) -> str | None:
    unknown = sorted({*answer.keep} - {each.id for each in shown.objects})
    if unknown:
        return f"keep の {'、'.join(map(str, unknown))} は、物の番号にありません"
    return None


OBJECT_REVIEW = DecisionPoint(
    name="object_review",
    title="名前が合っている物",
    answer_type=RightObjects,
    default_judge=Judge.HUMAN,
    find_fault=_find_fault,
    has_page=True,
)
