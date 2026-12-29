"""画像の編集の API が受け取るものと、返すものの形。"""

from typing import Annotated, Literal

from pydantic import Base64Bytes, BaseModel, ConfigDict, Field, StringConstraints

MAX_INSTRUCTION_LENGTH = 500


class ImageEditRequest(BaseModel):
    """家の画面の、どこをどう変えるか。"""

    model_config = ConfigDict(extra="forbid")

    picture: Annotated[
        Base64Bytes, Field(description="変える前の画像（JPEG）。作る画像も、同じ大きさになる")
    ]
    markup: Annotated[
        Base64Bytes | None,
        Field(description="囲んだ線だけを描いた、picture と同じ大きさの透明な PNG。囲んだときだけ"),
    ] = None
    instruction: Annotated[
        str,
        StringConstraints(strip_whitespace=True, min_length=1, max_length=MAX_INSTRUCTION_LENGTH),
    ]


class EditedImage(BaseModel):
    """作った画像。"""

    type: Literal["edited_image"] = "edited_image"
    picture: Annotated[str, Field(description="JPEG の画像を Base64 にしたもの")]


class ImageEditFailure(BaseModel):
    """作れなかった。"""

    type: Literal["image_edit_failure"] = "image_edit_failure"
    reason: Annotated[
        Literal["busy", "unavailable", "refused", "timeout"],
        Field(
            description="busy は混雑で、少し待つと作れることがある。"
            "unavailable は、設定を直すまで作れない。"
            "refused は、AI が指示か画像を断った。"
            "timeout は、待つ時間の上限までに作り終わらなかった"
        ),
    ]


type ImageEditEvent = Annotated[EditedImage | ImageEditFailure, Field(discriminator="type")]
