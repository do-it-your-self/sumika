"""画像を標準出力で渡すための準備。"""

import os
import sys
from typing import BinaryIO


def take_standard_output() -> BinaryIO:
    """計算のライブラリーが画面に出す文が画像に混ざらないように、そちらは標準エラーに向ける。"""
    output = os.fdopen(os.dup(sys.stdout.fileno()), "wb")
    os.dup2(sys.stderr.fileno(), sys.stdout.fileno())
    return output
