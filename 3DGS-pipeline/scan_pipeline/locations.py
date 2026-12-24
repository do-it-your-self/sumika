"""作業用のフォルダーと、その中の、1 つのスキャンが使う場所。"""

import os
from dataclasses import astuple, dataclass, fields
from pathlib import Path
from typing import Literal

from pipeline_setup.locations import PIPELINE_DIR

WORK_DIR_VARIABLE = "SCAN_PIPELINE_WORK_DIR"

type FolderName = Literal["frames", "cameras", "training", "version"]


def get_work_dir() -> Path:
    """環境変数で指定された場所を返す。指定が無ければ、リポジトリの scan-work にする。"""
    specified = os.environ.get(WORK_DIR_VARIABLE)
    if specified:
        return Path(specified).resolve()
    return PIPELINE_DIR.parent / "scan-work"


@dataclass(frozen=True)
class ScanFolders:
    """工程の結果を置くフォルダー。計算をやり直す単位で分け、ほかのスキャンと共有できる。

    工程が使う順に並べてある。
    """

    frames: Path
    """動画から選んだ写真。"""
    cameras: Path
    """写真を撮った位置。"""
    training: Path
    """学習した Splat。"""
    version: Path
    """Web 用の Splat と、物の名前と、寸法などの値。"""

    def get(self, name: FolderName) -> Path:
        return getattr(self, name)

    def all(self) -> tuple[Path, ...]:
        return astuple(self)


@dataclass(frozen=True)
class ScanInputs:
    video: Path
    """家の中を歩いて撮った動画。"""
    reference: Path
    """同じ家の、メートルの撮影位置が分かっている写真のフォルダー。"""


def folders_before(name: FolderName) -> list[FolderName]:
    """その工程より前の工程が、結果を置くフォルダー。"""
    names = [field.name for field in fields(ScanFolders)]
    return names[: names.index(name)]
