import tempfile
from collections.abc import Iterator
from pathlib import Path

import pytest


@pytest.fixture
def work_dir() -> Iterator[Path]:
    """テストごとに作り、終わったら消すフォルダー。"""
    with tempfile.TemporaryDirectory() as directory:
        yield Path(directory).resolve()
