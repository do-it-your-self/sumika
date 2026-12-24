"""物件を登録する。DB の制約では防げない食い違いは、ここで断る。"""

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property, PropertyScan
from app.properties.schemas import NewProperty
from app.properties.showable_scans import IS_SHOWABLE
from app.scans.models import FileRef


def register_property(session: Session, company: Company, new: NewProperty) -> Property:
    scan_ids = _find_scans_of_splats(session, [scan.splat_file_id for scan in new.scans])
    registered = Property(
        company_id=company.id,
        **new.model_dump(exclude={"scans"}),
        scans=[
            PropertyScan(scan_id=scan_ids[scan.splat_file_id], **scan.model_dump())
            for scan in new.scans
        ],
    )
    session.add(registered)
    session.commit()
    return registered


def _find_scans_of_splats(session: Session, splat_file_ids: list[int]) -> dict[int, int]:
    """Splat のファイルが、それぞれどのスキャンのものか。

    スキャンの番号は受け取らずに、ここで引く。別のスキャンのファイルと組み合わさらないようにする。
    """
    rows = session.execute(
        select(FileRef.id, FileRef.scan_id).where(FileRef.id.in_(splat_file_ids), IS_SHOWABLE)
    )
    scan_ids = {file_id: scan_id for file_id, scan_id in rows}
    if len(scan_ids) < len(splat_file_ids):
        raise HTTPException(404, "選んだスキャンが見つかりません。画面を読み込み直してください")
    return scan_ids
