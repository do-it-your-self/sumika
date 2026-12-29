from datetime import datetime
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Base64Bytes, BaseModel, ConfigDict, Field, FiniteFloat, model_validator

from app.objects.schemas import CoveringSplats, LabelDetail, Position
from app.viewing.schemas import Viewpoint

Point = tuple[FiniteFloat, FiniteFloat]
Line = Annotated[list[Point], Field(min_length=1)]
Lines = list[Line]
MAX_TEXT_LENGTH = 10_000
# 1 つのメモに貼れる画像の数
MAX_IMAGES = 5

ScreenLines = Annotated[
    Lines,
    Field(
        description="家の画面の上の線（囲んだ線）。点は x と y で、画面の中央が 0、"
        "画面の高さが 1。y は下が正",
    ),
]
NoteText = Annotated[str, Field(max_length=MAX_TEXT_LENGTH, description="ノートに書いた Markdown")]


class NoteStroke(BaseModel):
    """ノートの紙に手書きした 1 本の線。"""

    points: Line
    color: Literal["black", "red", "blue", "green"]
    width: Literal["thin", "medium", "thick"]


NoteLines = Annotated[
    list[NoteStroke],
    Field(
        description="ノートの紙に手書きした線。点は x と y で、紙の左上が 0、"
        "長さの 1 は、横に広げる前の紙の幅（352 px）",
    ),
]


class NoteImagePlace(BaseModel):
    """ノートに貼った画像の、紙の上の置き場所。長さの単位は、手書きの線と同じ。"""

    id: UUID
    x: FiniteFloat
    y: FiniteFloat
    width: Annotated[FiniteFloat, Field(gt=0)]
    ratio: Annotated[FiniteFloat, Field(gt=0, description="高さ ÷ 幅")]


class NoteImage(NoteImagePlace):
    """書いた人が送る、ノートに貼った画像。"""

    data: Annotated[
        Base64Bytes | None,
        Field(description="JPEG の画像。貼ったときに送り、残した後は送らない"),
    ] = None


class MemoNote(BaseModel):
    """メモのノート。残した後も、書き直せる所。"""

    text: NoteText
    note_strokes: NoteLines
    images: Annotated[list[NoteImage], Field(max_length=MAX_IMAGES)] = []


class MemoContent(MemoNote):
    """メモの、書いた人が残す所。"""

    model_config = ConfigDict(from_attributes=True)

    strokes: ScreenLines
    viewpoint: Annotated[Viewpoint, Field(description="書いたときの視点")]


class NewMemo(MemoContent):
    # ノートの無い画面を開いたままの人からも、残せるようにする
    text: NoteText = ""
    note_strokes: NoteLines = []
    anchor: Annotated[Position, Field(description="囲んだ線の所に見えている、家の表面の点")]
    splats: CoveringSplats
    object_id: Annotated[int | None, Field(description="囲んだ物。物でない所なら null")] = None
    thumbnail: Annotated[Base64Bytes, Field(description="書いたときの画面を縮めた JPEG の画像")]

    original_picture: Annotated[
        Base64Bytes | None,
        Field(description="AI で変える前の画面の JPEG の画像。変えた画像を残すときだけ"),
    ] = None
    edited_picture: Annotated[
        Base64Bytes | None,
        Field(description="AI で変えた JPEG の画像。original_picture と一緒に送る"),
    ] = None

    @model_validator(mode="after")
    def require_circle_and_note(self) -> Self:
        if not self.strokes:
            raise ValueError("メモを残したい場所を囲んでください")
        if not (self.text.strip() or self.note_strokes or self.images):
            raise ValueError("何か書いてから残してください")
        return self

    @model_validator(mode="after")
    def require_both_pictures(self) -> Self:
        if (self.original_picture is None) != (self.edited_picture is None):
            raise ValueError("変える前と後の画像は、両方を送ってください")
        return self


HasEditedPicture = Annotated[
    bool, Field(description="AI で変えた画像があるか。あれば、変える前と後の画像を読める")
]


class MemoObject(BaseModel):
    """メモを書いた物。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    label: LabelDetail


class MemoDetail(MemoContent):
    """残したメモ。"""

    id: int
    images: list[NoteImagePlace]
    anchor: Annotated[Position, Field(description="札を立てる点")]
    object: Annotated[MemoObject | None, Field(description="壁や床など、物でない所なら null")]
    has_edited_picture: HasEditedPicture
    created_at: datetime


class MemoScene(BaseModel):
    """メモを書いた場面。"""

    object: Annotated[MemoObject | None, Field(description="壁や床など、物でない所なら null")]
    text: NoteText
    note_strokes: NoteLines
    images: list[NoteImagePlace]
    has_edited_picture: HasEditedPicture
    viewpoint: Annotated[
        Viewpoint | None,
        Field(description="書いたときの視点。書いた後に、内見で見せる家が替わっていれば null"),
    ]


class MemoSummary(BaseModel):
    """一覧に出すメモ。"""

    id: int
    property_id: int
    property_name: str
    created_at: datetime
    scene: Annotated[
        MemoScene | None, Field(description="物件の掲載が終わっていて、見られないときは null")
    ] = None
