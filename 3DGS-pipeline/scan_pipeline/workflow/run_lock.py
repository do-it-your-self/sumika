"""同じフォルダーに、2 つの処理が同時に書かないようにする。

鍵は OS が持つので、処理が異常に終わっても残らない。
"""

from collections.abc import Iterable, Iterator
from contextlib import ExitStack, contextmanager
from pathlib import Path

from filelock import FileLock, Timeout

from scan_pipeline.errors import PipelineError

# 状態を見るコマンドが、一瞬だけ鍵を取ることがある
WAIT_S = 1


@contextmanager
def hold_folders(folders: Iterable[Path]) -> Iterator[None]:
    with ExitStack() as held:
        for folder in folders:
            lock = _lock_of(folder)
            Path(lock.lock_file).parent.mkdir(parents=True, exist_ok=True)
            try:
                lock.acquire(timeout=WAIT_S)
            except Timeout as error:
                raise PipelineError(f"{folder} に書く処理が、ほかで流れています") from error
            held.callback(lock.release)
        yield


def is_held(folder: Path) -> bool:
    lock = _lock_of(folder)
    if not Path(lock.lock_file).exists():
        return False
    try:
        lock.acquire(timeout=0)
    except Timeout:
        return True
    lock.release()
    return False


def _lock_of(folder: Path) -> FileLock:
    return FileLock(folder / "records" / "run.lock")
