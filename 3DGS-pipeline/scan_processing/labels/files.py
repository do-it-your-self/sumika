"""Splat の粒の名前と物の番号を、ファイルに書き、読む。

splat-labels.bin は 1 粒 1 バイトの名前の番号、splat-labels-objects.bin は 1 粒 2 バイトの物の番号
で、どちらも .sog の粒の並び順。番号の意味は splat-labels.json に書く。
"""

import hashlib
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

import numpy as np
from pydantic import BaseModel, ConfigDict

PREFIX = "splat-labels"
NAMES_FILE = f"{PREFIX}.bin"
OBJECTS_FILE = f"{PREFIX}-objects.bin"
TABLE_FILE = f"{PREFIX}.json"
FILES = (NAMES_FILE, OBJECTS_FILE, TABLE_FILE)
OBJECT_TYPE = np.dtype("<u2")


class _Part(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)


class LabeledFile(_Part):
    """粒に名前を付けた .sog。ほかのファイルの粒には使えない。"""

    file: str
    sha256: str


class SplatLabel(_Part):
    id: int
    name: str
    ja: str
    kind: Literal["surface", "object", "unknown"]


NO_LABEL = SplatLabel(id=0, name="unknown", ja="不明", kind="unknown")


class Box(_Part):
    min: tuple[float, float, float]
    max: tuple[float, float, float]


class SplatObject(_Part):
    id: int
    label: int
    splats: int
    """粒の数。"""
    box: Box
    """ブラウザーの座標の、物が入る範囲。"""


class LabelTable(_Part):
    format: Literal["splat-labels/1"] = "splat-labels/1"
    splat: LabeledFile
    splats: int
    """粒の数。"""
    labels: list[SplatLabel]
    objects: list[SplatObject]
    method: dict[str, Any]
    """どう決めたか。"""


@dataclass(frozen=True)
class LabeledSplats:
    labels: np.ndarray
    """粒ごとの名前の番号。"""
    objects: np.ndarray
    """粒ごとの物の番号。物に入っていない粒は 0。"""
    table: LabelTable


def describe_file(path: Path) -> LabeledFile:
    with path.open("rb") as file:
        return LabeledFile(file=path.name, sha256=hashlib.file_digest(file, "sha256").hexdigest())


def write_labels(folder: Path, splats: LabeledSplats) -> None:
    (folder / NAMES_FILE).write_bytes(splats.labels.astype(np.uint8).tobytes())
    (folder / OBJECTS_FILE).write_bytes(splats.objects.astype(OBJECT_TYPE).tobytes())
    table = splats.table.model_dump_json(indent=1)
    (folder / TABLE_FILE).write_text(table, encoding="utf-8")


def read_labels(folder: Path) -> LabeledSplats:
    return LabeledSplats(
        np.fromfile(folder / NAMES_FILE, np.uint8),
        np.fromfile(folder / OBJECTS_FILE, OBJECT_TYPE),
        LabelTable.model_validate_json((folder / TABLE_FILE).read_text(encoding="utf-8")),
    )
