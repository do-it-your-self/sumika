"""定義の場所と、そろえたものの置き場所。"""

import os
from pathlib import Path

PIPELINE_DIR = Path(__file__).resolve().parent.parent
DEPENDENCIES_DIR = PIPELINE_DIR / "dependencies"
INSTALL_DIR_VARIABLE = "SCAN_PIPELINE_INSTALL_DIR"


def get_install_dir() -> Path:
    """環境変数で指定された場所を返す。指定が無ければ 3DGS-pipeline/installed にする。"""
    specified = os.environ.get(INSTALL_DIR_VARIABLE)
    if specified:
        return Path(specified).resolve()
    return PIPELINE_DIR / "installed"
