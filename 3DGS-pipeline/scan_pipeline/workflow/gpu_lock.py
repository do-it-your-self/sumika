"""GPU を使う工程を、この PC で同時に 1 つだけ流す。

GPU のメモリーは 1 つの工程でほとんど使い切るので、2 つのスキャンを同時に流すと足りなくなる。
"""

import logging
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from filelock import FileLock, Timeout

logger = logging.getLogger(__name__)
# 作業用のフォルダーが違うスキャンとも、同じ鍵を取り合う
LOCK_FILE = Path(tempfile.gettempdir()) / "scan-pipeline-gpu.lock"


@contextmanager
def hold_gpu() -> Iterator[None]:
    """ほかのスキャンが GPU を使っていれば、終わるまで待つ。"""
    lock = FileLock(LOCK_FILE)
    try:
        lock.acquire(timeout=0)
    except Timeout:
        logger.info("ほかのスキャンが GPU を使っているので、終わるのを待ちます")
        lock.acquire()
    try:
        yield
    finally:
        lock.release()
