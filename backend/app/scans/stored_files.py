"""スキャンのファイルを、保存先から取り出す。"""

from pathlib import Path

from fastapi import HTTPException

from app.scans.models import FileRef


def find_local_file(file: FileRef) -> Path:
    """このパソコンにあるファイルの場所。返せないときは、理由を付けたエラーにする。"""
    root = file.storage_root
    if root.storage != "local":
        raise HTTPException(501, f"保存先が {root.storage} のファイルは、まだ返せません")
    path = Path(root.location) / file.path
    if not path.is_file():
        raise HTTPException(404, f"{path.name} が保存先にありません")
    return path
