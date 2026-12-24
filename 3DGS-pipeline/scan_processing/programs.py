"""外部のソフトを動かす。命令と、ソフトが書いた文は、ログに残す。"""

import logging
import os
import subprocess
import tempfile
from collections import deque
from collections.abc import Collection, Iterable, Iterator, Mapping, Sequence
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from pathlib import Path
from typing import IO

from scan_processing.errors import ProgramFailed

logger = logging.getLogger(__name__)
SHOWN_ERROR_LINES = 10
CHECK_EVERY_S = 0.2
# 端末に打った文字を渡さない。ffmpeg は q を受け取ると、途中でも成功として終わる
NO_INPUT = subprocess.DEVNULL


def run_program(
    command: Sequence[str | Path],
    *,
    cwd: Path | None = None,
    variables: Mapping[str, str] | None = None,
) -> None:
    """終わるまで待つ。長くかかるソフトの経過が分かるように、書いた文を 1 行ずつログに流す。

    variables は、今の環境変数に加えるもの。
    """
    logger.debug("%s", subprocess.list2cmdline(command))
    streams = {"stdin": NO_INPUT, "stdout": subprocess.PIPE, "stderr": subprocess.STDOUT}
    place = {"cwd": cwd, "env": os.environ | (variables or {})}
    with (
        subprocess.Popen(
            command, **streams, **place, encoding="utf-8", errors="replace"
        ) as process,
        ThreadPoolExecutor(1) as reader,
    ):
        try:
            # ここで読むと、次の行が来るまで Ctrl+C を受け取れない。COLMAP には、Ctrl+C で
            # 終わりかけたまま、何も書かずに止まってしまう計算がある
            reading = reader.submit(_log_lines, process.stdout)
            while not reading.done():
                wait([reading], timeout=CHECK_EVERY_S)
            last_lines = reading.result()
        except BaseException:
            process.kill()
            raise
    _check(command, process.returncode, last_lines)


def _log_lines(lines: Iterable[str]) -> Collection[str]:
    """最後の数行を返す。"""
    last_lines = deque(maxlen=SHOWN_ERROR_LINES)
    for line in lines:
        logger.debug("%s", line.rstrip())
        last_lines.append(line.rstrip())
    return last_lines


def read_output(command: Sequence[str | Path]) -> str:
    """終わるまで待ち、標準出力を受け取る。"""
    logger.debug("%s", subprocess.list2cmdline(command))
    completed = subprocess.run(
        command, stdin=NO_INPUT, capture_output=True, encoding="utf-8", errors="replace"
    )
    _finish(command, completed.returncode, completed.stderr)
    return completed.stdout


@contextmanager
def open_output(command: Sequence[str | Path], *, cwd: Path | None = None) -> Iterator[IO[bytes]]:
    """標準出力を、流れてくるそばから読む。読むのをやめると、ソフトも止める。"""
    logger.debug("%s", subprocess.list2cmdline(command))
    # パイプで受けると、読まれない文がたまったときにソフトが止まるので、ファイルに書かせる
    with tempfile.TemporaryFile() as messages:
        with subprocess.Popen(
            command, stdin=NO_INPUT, stdout=subprocess.PIPE, stderr=messages, cwd=cwd
        ) as process:
            try:
                yield process.stdout
            except BaseException:
                process.kill()
                raise
        messages.seek(0)
        text = messages.read().decode("utf-8", errors="replace")
    _finish(command, process.returncode, text)


def _finish(command: Sequence[str | Path], returncode: int, messages: str) -> None:
    messages = messages.strip()
    if messages:
        logger.debug("%s", messages)
    _check(command, returncode, messages.splitlines()[-SHOWN_ERROR_LINES:])


def _check(command: Sequence[str | Path], returncode: int, last_lines: Collection[str]) -> None:
    if returncode != 0:
        name = Path(command[0]).stem
        message = f"{name} が失敗しました（終了コード {returncode}）"
        raise ProgramFailed("\n".join([message, *last_lines]))
