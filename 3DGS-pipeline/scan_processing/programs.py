"""外部のソフトを動かす。命令と、ソフトが書いた文は、ログに残す。"""

import logging
import subprocess
import tempfile
from collections import deque
from collections.abc import Collection, Iterator, Sequence
from contextlib import contextmanager
from pathlib import Path
from typing import IO

from scan_processing.errors import ProcessingError

logger = logging.getLogger(__name__)
SHOWN_ERROR_LINES = 10
# 端末に打った文字を渡さない。ffmpeg は q を受け取ると、途中でも成功として終わる
NO_INPUT = subprocess.DEVNULL


def run_program(command: Sequence[str | Path]) -> None:
    """終わるまで待つ。長くかかるソフトの経過が分かるように、書いた文を 1 行ずつログに流す。"""
    logger.debug("%s", subprocess.list2cmdline(command))
    last_lines = deque(maxlen=SHOWN_ERROR_LINES)
    streams = {"stdin": NO_INPUT, "stdout": subprocess.PIPE, "stderr": subprocess.STDOUT}
    with subprocess.Popen(command, **streams, encoding="utf-8", errors="replace") as process:
        try:
            for line in process.stdout:
                logger.debug("%s", line.rstrip())
                last_lines.append(line.rstrip())
        except BaseException:
            process.kill()
            raise
    _check(command, process.returncode, last_lines)


def read_output(command: Sequence[str | Path]) -> str:
    """終わるまで待ち、標準出力を受け取る。"""
    logger.debug("%s", subprocess.list2cmdline(command))
    completed = subprocess.run(
        command, stdin=NO_INPUT, capture_output=True, encoding="utf-8", errors="replace"
    )
    _finish(command, completed.returncode, completed.stderr)
    return completed.stdout


@contextmanager
def open_output(command: Sequence[str | Path]) -> Iterator[IO[bytes]]:
    """標準出力を、流れてくるそばから読む。読むのをやめると、ソフトも止める。"""
    logger.debug("%s", subprocess.list2cmdline(command))
    # パイプで受けると、読まれない文がたまったときにソフトが止まるので、ファイルに書かせる
    with tempfile.TemporaryFile() as messages:
        with subprocess.Popen(
            command, stdin=NO_INPUT, stdout=subprocess.PIPE, stderr=messages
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
        reason = "\n".join(last_lines)
        raise ProcessingError(f"{name} が失敗しました（終了コード {returncode}）\n{reason}")
