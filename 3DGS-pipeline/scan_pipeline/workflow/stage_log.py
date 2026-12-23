"""工程の経過を、画面とファイルに書く。"""

import logging
import sys
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

LOGGERS = (logging.getLogger("scan_pipeline"), logging.getLogger("scan_processing"))


def show_on_screen() -> None:
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(logging.INFO)
    _attach(handler)


@contextmanager
def write_to(path: Path) -> Iterator[None]:
    """外部のソフトの出力などの細かい経過も含めて、ファイルに書き足す。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    handler = logging.FileHandler(path, encoding="utf-8")
    handler.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
    _attach(handler)
    try:
        yield
    finally:
        for logger in LOGGERS:
            logger.removeHandler(handler)
        handler.close()


def _attach(handler: logging.Handler) -> None:
    for logger in LOGGERS:
        # ここでは全部を通し、どこまで書くかは handler が決める
        logger.setLevel(logging.DEBUG)
        logger.addHandler(handler)
