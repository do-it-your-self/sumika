"""入れる先のドライブに、空きがあるかを確かめる。"""

import shutil
from pathlib import Path

from pipeline_setup.errors import SetupError
from pipeline_setup.sizes import gigabytes

# 展開する前の圧縮ファイルなど、入れている間だけ使う分
WORKING_BYTES = 1_000_000_000


def ensure_free_space(folder: Path, size_bytes: int) -> None:
    """これから入れる大きさの分の空きが無ければ、止まる。"""
    needed = size_bytes + WORKING_BYTES
    try:
        free = shutil.disk_usage(folder).free
    except OSError as error:
        raise SetupError(f"{folder} の空きを調べられません: {error}") from error
    if free < needed:
        raise SetupError(
            f"{folder} の空きが足りません"
            f"（要る空き {gigabytes(needed)}、今の空き {gigabytes(free)}）"
        )
