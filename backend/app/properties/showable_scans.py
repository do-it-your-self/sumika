"""物件に付けられるスキャンを探す。"""

from pathlib import PurePosixPath

from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.photos.first_photo import first_photo_id_of
from app.properties.schemas import ShowableScan
from app.scans.models import FileRef, Scan
from app.scans.ownership import is_available_to

# 内見で見せられる Splat のファイル。最初に立つ位置を写真から決めるので、撮った写真も要る
IS_SHOWABLE = and_(FileRef.role == "splat", first_photo_id_of(FileRef.scan_id).is_not(None))


def find_showable_scans(session: Session, company: Company) -> list[ShowableScan]:
    """その会社の物件に付けられるスキャンを、新しい順に返す。"""
    rows = session.execute(
        select(FileRef.id, FileRef.path, Scan.name, first_photo_id_of(Scan.id))
        .join(Scan, FileRef.scan_id == Scan.id)
        .where(IS_SHOWABLE, is_available_to(company))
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
