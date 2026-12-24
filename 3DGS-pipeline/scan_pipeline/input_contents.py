"""入力の中身を見分ける値。

置き場所も名前も同じまま差し替えられた入力に、気づくためのもの。流したときに記録し、次に流すときに
見比べる。
"""

import hashlib
from pathlib import Path
from typing import Any

from scan_pipeline.locations import ScanInputs
from scan_processing.cameras.reference import MODEL, PHOTOS

SHOWN_DIGITS = 12


def describe_contents(inputs: ScanInputs) -> dict[str, Any]:
    """入力の名前ごとの値。片づけてあって無い入力は、入れない。"""
    contents = {}
    if inputs.video.exists():
        contents["video"] = _count_bytes(inputs.video)
    if inputs.reference.exists():
        contents["reference"] = {
            PHOTOS: _count_bytes(inputs.reference / PHOTOS),
            # 撮影位置だけを直しても、ファイルの大きさは変わらない
            MODEL: _hash_files(inputs.reference / MODEL),
        }
    return contents


def _count_bytes(path: Path) -> int:
    """フォルダーは、中のファイルを全部足す。"""
    return sum(file.stat().st_size for file in (path, *path.rglob("*")) if file.is_file())


def _hash_files(folder: Path) -> str:
    total = hashlib.sha256()
    for path in sorted(path for path in folder.glob("*") if path.is_file()):
        with path.open("rb") as file:
            total.update(path.name.encode() + hashlib.file_digest(file, "sha256").digest())
    return total.hexdigest()[:SHOWN_DIGITS]
