"""窓やドアを代表する写真に、どれを使うか。画面で見せ、あとで人や AI がその物を見るときにも使う。"""

from pathlib import Path

from pydantic import BaseModel, Field

from scan_pipeline.decisions.point import Answer, DecisionPoint, Judge, Question


class PhotoToChoose(BaseModel, frozen=True):
    photo: str
    visible_splats: int
    """写っている粒の数。"""
    agreeing_splats: int
    """そのうち、写真の切り抜きの名前も同じ粒の数。"""
    in_frame: bool
    """全体が、写真からはみ出さずに写っているか。"""
    picture: str
    """粒のある所に赤い枠を描いて、まわりごと切り取った画像。"""


class PhotosToChoose(BaseModel, frozen=True):
    label: str
    photos: list[PhotoToChoose]
    """よく写っている順。"""
    folder: Path = Field(exclude=True)
    """picture のあるフォルダー。置き場所を移しても、前の答えを使えるように、材料には数えない。"""


class ThumbnailChoice(Answer):
    photo: str
    """選んだ写真の名前。"""


def _judge_by_rule(shown: PhotosToChoose) -> ThumbnailChoice:
    return ThumbnailChoice(
        photo=shown.photos[0].photo, reason="名前の合う粒が多く、全体が大きく写っている順の 1 枚目"
    )


def _find_fault(shown: PhotosToChoose, answer: ThumbnailChoice) -> str | None:
    if answer.photo not in {each.photo for each in shown.photos}:
        return f"photo の {answer.photo} は、候補の写真にありません"
    return None


def _ask(shown: PhotosToChoose) -> Question:
    return Question(
        f"画像は、家の中の同じ{shown.label}が写っている写真を、赤い枠のまわりで切り取ったもの"
        "です。次の一覧と同じ順に並んでいます。\n\n"
        f"{shown.model_dump_json(indent=1)}\n\n"
        f"この{shown.label}を代表する写真を 1 枚選び、photo に名前を書いてください。全体が"
        "はっきりと、様子を確かめられる近さで、ふつうの目の高さから写っているものがよいです。\n"
        "reason には、そう決めた理由を、1、2 文で書いてください。",
        tuple(shown.folder / each.picture for each in shown.photos),
    )


THUMBNAIL_CHOICE = DecisionPoint(
    name="thumbnail_choice",
    title="代表の写真に、どれを使うか",
    answer_type=ThumbnailChoice,
    default_judge=Judge.RULE,
    rule=_judge_by_rule,
    question=_ask,
    find_fault=_find_fault,
)
