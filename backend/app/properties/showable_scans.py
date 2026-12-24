"""物件に付けられるスキャンを探す。"""

from pathlib import PurePosixPath

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.photos.first_photo import first_photo_id_of
from app.properties.schemas import ShowableScan
from app.scans.models import FileRef, Scan


def find_showable_scans(session: Session) -> list[ShowableScan]:
    """Splat のあるスキャンを、新しい順に返す。"""
    rows = session.execute(
        select(FileRef.id, FileRef.path, Scan.name, first_photo_id_of(Scan.id))
        .join(Scan, FileRef.scan_id == Scan.id)
        .where(FileRef.role == "splat")
        .order_by(FileRef.id.desc())
    )
    return [
        ShowableScan(
            splat_file_id=file_id,
            splat_file_name=PurePosixPath(path).name,
            scan_name=scan_name,
            photo_id=photo_id,
        )
        for file_id, path, scan_name, photo_id in rows
    ]
