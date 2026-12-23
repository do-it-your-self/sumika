"""定義の場所と、そろえたものの置き場所。"""

import os
from pathlib import Path

from pipeline_setup.errors import SetupError

PIPELINE_DIR = Path(__file__).resolve().parent.parent
DEPENDENCIES_DIR = PIPELINE_DIR / "dependencies"
INSTALL_DIR_VARIABLE = "SCAN_PIPELINE_INSTALL_DIR"
DOCKER_DIR_VARIABLE = "SCAN_PIPELINE_DOCKER_DIR"


def get_install_dir() -> Path:
    """環境変数で指定された場所を返す。指定が無ければ 3DGS-pipeline/installed にする。"""
    specified = os.environ.get(INSTALL_DIR_VARIABLE)
    if specified:
        return Path(specified).resolve()
    return PIPELINE_DIR / "installed"


def get_docker_dir() -> Path:
    """Docker がデータを置いているフォルダー。

    Docker に聞いても仮想マシンの中の場所しか分からないので、使う人に指定してもらう。
    """
    specified = os.environ.get(DOCKER_DIR_VARIABLE)
    if not specified:
        raise SetupError(
            "Docker がデータを置いているドライブが分かりません。"
            f"そのドライブのフォルダーを、環境変数 {DOCKER_DIR_VARIABLE} に入れてください"
        )
    return Path(specified).resolve()
