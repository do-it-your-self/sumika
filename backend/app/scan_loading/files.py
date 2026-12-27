"""成果物のファイルを、data/ の下のパス（scans/ から始まる）で入れる。"""

import hashlib
from pathlib import Path

from sqlalchemy.orm import Session

from app.scans.models import FileRef, Scan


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
            path=path,
            bytes=self.locate(path).stat().st_size,
        )
        self._session.add(file)
        return file
