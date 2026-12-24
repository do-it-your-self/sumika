"""写真から探す物の名前。"""

import tomllib
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, TypeAdapter

KNOWN_LABELS = Path(__file__).with_name("known_labels.toml")
# 粒 1 つの番号を 1 バイトで書く。0 は、名前の付かなかった粒
MAX_ID = 255


class LabelKind(StrEnum):
    SURFACE = "surface"
    """壁・床・地面・空など、家や部屋の外側をつくる面。"""
    OBJECT = "object"


class LabelGroup(StrEnum):
    ALWAYS = "always"
    """どの家でも必ず探す。"""
    USUAL = "usual"
    """ふだんは探す。"""
    NEVER = "never"
    """小さすぎるので探さない。"""


class NewLabel(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    name: str = Field(pattern=r"^[a-z][a-z0-9_]*$")
    """値や設定で使う名前。"""
    ja: str = Field(min_length=1)
    """画面に出す名前。"""
    kind: LabelKind
    prompt: str = Field(min_length=1)
    """SAM 3 に渡す英語の言葉。"""


class Label(NewLabel):
    id: int = Field(ge=1, le=MAX_ID)
    """粒に付ける番号。"""


class KnownLabel(Label):
    group: LabelGroup


def read_known_labels() -> list[KnownLabel]:
    table = tomllib.loads(KNOWN_LABELS.read_text(encoding="utf-8"))
    return TypeAdapter(list[KnownLabel]).validate_python(table["labels"], strict=False)
