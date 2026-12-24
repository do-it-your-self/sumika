"""家の中の物や床の値と関係を、ファイルに書き、読む。sumika が読み込む。

物などは ref で指す。スキャン全体は scan、床の段は level:<番号>、物は object:<番号>、窓とドアは
opening:<物の番号>。
"""

from enum import StrEnum
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict

from scan_processing.labels.object_photos import ObjectPhoto

SCAN = "scan"


class _Item(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class Entity(_Item):
    """値を付けるもの。"""

    type: Literal["scan", "level", "object"]
    ref: str


class Opening(_Item):
    """窓かドア。"""

    type: Literal["opening"] = "opening"
    ref: str
    object: str
    """窓やドアである物の ref。"""
    kind: Literal["window", "door"]


class Relation(_Item):
    """subject（主）と target（相手）の関係。どちらも ref で指す。"""

    ref: str
    kind: Literal["on_level", "near", "below"]
    subject: str
    target: str


class Source(StrEnum):
    """値の出どころ。"""

    PERSON = "human_input"
    MEASURED = "measured_3dgs"
    AI = "ai_estimate"


class Fact(_Item):
    """subject の ref が指すものの値。長さは m。"""

    subject: str
    key: str
    value: Any
    unit: Literal["m"] | None = None
    source: Source = Source.MEASURED
    method: dict[str, Any]
    """求め方。tool に工程の名前、detail に説明を書く。"""
    uncertainty: dict[str, Any] | None = None
    evidence: list[dict[str, str]] | None = None
    """見て決めた写真。"""
    status: Literal["candidate"] | None = None
    """疑わしいので採用しない値に付ける。"""


class RankedPhoto(ObjectPhoto):
    rank: int
    """よく写っている順。1 から。"""


class PhotosOfObject(_Item):
    object: int
    photos: list[RankedPhoto]


class ScenePart(_Item):
    """値のファイル。1 つの工程で決めた値をまとめる。"""

    format: Literal["scene-part/1"] = "scene-part/1"
    entities: list[Opening | Entity] = []
    relations: list[Relation] = []
    facts: list[Fact] = []
    object_photos: list[PhotosOfObject] = []


def describe_length(
    subject: str,
    key: str,
    value_m: float,
    method: dict[str, Any],
    *,
    plus_minus_m: float | None = None,
    **others: Any,
) -> Fact:
    """長さの値。plus_minus_m は、どれだけ動きうるか。"""
    uncertainty = None
    if plus_minus_m is not None:
        uncertainty = {"plus_minus": round_mm(plus_minus_m)}
    return Fact(
        subject=subject,
        key=key,
        value=round_mm(value_m),
        unit="m",
        method=method,
        uncertainty=uncertainty,
        **others,
    )


def write_part(path: Path, part: ScenePart) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(part.model_dump_json(indent=1, exclude_none=True), encoding="utf-8")


def read_part(path: Path) -> ScenePart:
    return ScenePart.model_validate_json(path.read_text(encoding="utf-8"))


def round_mm(values: Any) -> Any:
    """ファイルには、ミリメートルまで書く。"""
    return np.asarray(values, float).round(3).tolist()
