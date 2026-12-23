"""COLMAP のコマンドを動かす。

時間のかかる計算は、GPU を使えるコマンドに任せる。モデルの読み書きは pycolmap で行う。
"""

from collections.abc import Iterable, Mapping
from pathlib import Path

import pycolmap

from scan_processing.programs import run_program


def run_colmap(colmap: str, command: str, options: Mapping[str, object]) -> None:
    # 標準のままだと、利用者の一時フォルダーに、ログのファイルを毎回増やす
    arguments = ["--log_target", "stderr", "--log_color", "0"]
    for name, value in options.items():
        arguments += [f"--{name}", str(value)]
    run_program([colmap, command, *arguments])


def write_list(path: Path, lines: Iterable[str]) -> Path:
    """写真の名前などを、1 行に 1 つずつ書く。COLMAP に渡す一覧も、この形にする。"""
    path.write_text("".join(f"{line}\n" for line in lines), encoding="utf-8", newline="\n")
    return path


def leave_out(model: pycolmap.Reconstruction, image_ids: Iterable[int]) -> None:
    """写真をモデルから外す。その写真でしか見えていない点も消える。"""
    for image_id in image_ids:
        model.deregister_frame(model.image(image_id).frame_id)
