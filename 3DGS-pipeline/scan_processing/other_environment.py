"""描画用や切り抜き用の環境の Python で gpu_programs のプログラムを動かし、画像を受け取る。"""

import math
from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np

from scan_processing.programs import open_output

CODE_DIR = Path(__file__).parents[1]


def read_pictures(
    python: str, program: str, arguments: Sequence[Path], shapes: Sequence[tuple[int, ...]]
) -> Iterator[np.ndarray]:
    """program が標準出力へ続けて書く、1 バイトずつの画像を、shapes の形にして順に返す。"""
    command = [python, "-m", f"scan_processing.gpu_programs.{program}", *arguments]
    with open_output(command, cwd=CODE_DIR) as stream:
        for shape in shapes:
            data = stream.read(math.prod(shape))
            if len(data) < math.prod(shape):
                return  # 途中で終わった。open_output が理由を出す
            yield np.frombuffer(data, np.uint8).reshape(shape)
