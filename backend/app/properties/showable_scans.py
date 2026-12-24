"""物件に付けられるスキャンを探す。"""

from pathlib import PurePosixPath

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.photos.models import Photo
from app.properties.schemas import ShowableScan
from app.scans.models import FileRef, Scan


def find_showable_scans(session: Session) -> list[ShowableScan]:
    """Splat のあるスキャンを、新しい順に返す。"""
    first_photo_id = (
        select(func.min(Photo.id))
        .where(Photo.scan_id == Scan.id, Photo.kind == "real")
        .scalar_subquery()
    )
    rows = session.execute(
        select(FileRef.id, FileRef.path, Scan.name, first_photo_id)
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
