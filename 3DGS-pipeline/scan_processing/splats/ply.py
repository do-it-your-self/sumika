"""Splat の PLY ファイルを読む。描画用の環境の Python 3.10 でも使う。"""

from dataclasses import dataclass
from pathlib import Path

import numpy as np

from scan_processing.errors import ProcessingError


@dataclass(frozen=True)
class _Header:
    splats: int
    """粒の数。"""
    values: np.dtype
    """粒 1 つに並ぶ値の名前と型。"""
    size: int
    """見出しのバイト数。値は、このあとに続く。"""


def read_splats(path: Path) -> np.ndarray:
    """粒を、値の名前（x や opacity など）で引ける配列で返す。並び順は、ファイルのまま。"""
    if not is_whole(path):
        raise ProcessingError(f"{path.name} が、途中で切れています")
    header = _read_header(path)
    return np.fromfile(path, header.values, offset=header.size)


def count_splats(path: Path) -> int:
    return _read_header(path).splats


def is_whole(path: Path) -> bool:
    """最後まで書かれているか。書いている途中でソフトが止まると、粒が足りない。"""
    header = _read_header(path)
    if header is None:
        return False
    return path.stat().st_size == header.size + header.splats * header.values.itemsize


def _read_header(path: Path) -> _Header | None:
    splats = 0
    names = []
    with path.open("rb") as file:
        for line in file:
            words = line.decode("ascii").split()
            if words[:2] == ["element", "vertex"]:
                splats = int(words[2])
            elif words[:2] == ["property", "float"]:
                names.append(words[2])
            elif words == ["end_header"]:
                return _Header(splats, np.dtype([(name, "<f4") for name in names]), file.tell())
    return None
