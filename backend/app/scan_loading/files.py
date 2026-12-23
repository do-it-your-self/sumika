"""成果物のファイルの場所を、保存先（storage_roots）とその下のパス（file_refs）で入れる。"""

import hashlib
from pathlib import Path

from sqlalchemy.orm import Session

from app.scans.models import FileRef, Scan, StorageRoot

DATA_ROOT = "data"


def ensure_storage_root(session: Session, data_dir: Path) -> None:
    """data/ を指す保存先が無ければ足す。

    もうある行は書き換えない。S3 に移したあとで、ローカルの data/ に戻してしまわないようにする。
    """
    root = session.get(StorageRoot, DATA_ROOT)
    if root is None:
        session.add(StorageRoot(name=DATA_ROOT, storage="local", location=data_dir.as_posix()))
        session.flush()
    elif root.storage == "local" and Path(root.location) != data_dir:
        raise ValueError(
            f"保存先 {DATA_ROOT} は {root.location} を指しています。{data_dir} からは読み込めません"
        )


class ScanFiles:
    """スキャンのファイル。パスはどれも、data/ の下のもの。"""

    def __init__(self, session: Session, scan: Scan, data_dir: Path) -> None:
        self._session = session
        self._scan = scan
        self._data_dir = data_dir

    def locate(self, path: str) -> Path:
        return self._data_dir / path

    def add(self, role: str, path: str) -> FileRef:
        """ファイルを、大きさとハッシュと一緒に入れる。"""
        file = self.add_without_hash(role, path)
        with self.locate(path).open("rb") as content:
            file.sha256 = hashlib.file_digest(content, "sha256").hexdigest()
        return file

    def add_without_hash(self, role: str, path: str) -> FileRef:
        """写真のように、数が多くてハッシュに時間がかかるもの。"""
        file = FileRef(
            scan_id=self._scan.id,
            role=role,
            root=DATA_ROOT,
            path=path,
            bytes=self.locate(path).stat().st_size,
        )
        self._session.add(file)
        return file
