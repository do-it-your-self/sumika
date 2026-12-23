"""外部のコマンドを動かす。"""

import shutil
import subprocess
from pathlib import Path

from pipeline_setup.errors import SetupError


def run(
    command: list[str],
    *,
    directory: Path | None = None,
    environment: dict[str, str] | None = None,
) -> None:
    """コマンドの出力を画面に流しながら動かす。"""
    completed = subprocess.run(
        [find_program(command[0]), *command[1:]], cwd=directory, env=environment
    )
    if completed.returncode != 0:
        raise SetupError(f"{' '.join(command)} が失敗しました（終了コード {completed.returncode}）")


def read_output(command: list[str]) -> str:
    """コマンドの出力を、画面に出さずに受け取る。"""
    completed = subprocess.run(
        [find_program(command[0]), *command[1:]],
        capture_output=True,
        encoding="utf-8",
        errors="replace",
    )
    if completed.returncode != 0:
        raise SetupError(f"{' '.join(command)} が失敗しました: {completed.stderr.strip()}")
    return completed.stdout


def find_program(name: str) -> str:
    path = shutil.which(name)
    if path is None:
        raise SetupError(f"{name} が見つかりません。先に {name} を入れてください")
    return path
