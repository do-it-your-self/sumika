"""学習した Splat を、ブラウザーで読む .sog に変える。

学習の座標は y が下、ブラウザーの座標は y が上を向く。
.sog は、圧縮するときに粒を並べ替え、値も丸める。物の名前は粒の並び順で対応させるので、
できた .sog から読み戻した粒に付ける。
"""

from collections.abc import Sequence
from pathlib import Path

import numpy as np

from scan_processing.programs import run_program

SOG_VERSION = 2


def make_web_splat(
    splat_transform: str,
    splat: Path,
    box: tuple[Sequence[float], Sequence[float]] | None,
    output: Path,
) -> None:
    """box は、残す範囲の一番小さい角と一番大きい角。ブラウザーの座標の x、y、z で渡す。"""
    options = ["--filter-nan", "--rotate", "180,0,0"]
    if box is not None:
        (left, bottom, back), (right, top, front) = box
        # splat-transform の中の座標は、x と y の向きが逆になる
        inside = (-right, -top, back, -left, -bottom, front)
        options.append(f"--filter-box={','.join(map(str, inside))}")
    run_program([splat_transform, "--sog-version", str(SOG_VERSION), splat, *options, output])


def turn_over(points: np.ndarray) -> np.ndarray:
    """学習の座標の位置を、ブラウザーの座標にする。逆に使っても同じ。"""
    return points * (1, -1, -1)


def read_back(splat_transform: str, web_splat: Path, output: Path) -> None:
    """.sog の粒を、並び順のまま PLY に書く。"""
    run_program([splat_transform, "--ply-logit-opacity", web_splat, output])
