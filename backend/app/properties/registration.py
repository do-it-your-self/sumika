"""物件を登録する。DB の制約では防げない食い違いは、ここで断る。"""

from datetime import UTC, datetime

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property, PropertyScan
from app.properties.schemas import NewProperty
from app.properties.showable_scans import IS_SHOWABLE
from app.scans.models import FileRef, Scan
from app.scans.ownership import is_available_to


def register_property(session: Session, company: Company, new: NewProperty) -> Property:
    scans = _lock_scans_of_splats(session, company, [scan.splat_file_id for scan in new.scans])
    for scan in scans.values():
        scan.company_id = company.id
    now = datetime.now(UTC)
    registered = Property(
        company_id=company.id,
        created_at=now,
        updated_at=now,
        **new.model_dump(exclude={"scans"}),
        scans=[
            PropertyScan(scan_id=scans[scan.splat_file_id].id, **scan.model_dump())
            for scan in new.scans
        ],
    )
    session.add(registered)
    session.commit()
    return registered


def _lock_scans_of_splats(
    session: Session, company: Company, splat_file_ids: list[int]
) -> dict[int, Scan]:
    """Splat のファイルが、それぞれどのスキャンのものか。

    スキャンの番号は受け取らずに、ここで引く。別のスキャンのファイルと組み合わさらないようにする。
    2 つの会社が同時に同じスキャンを選んでも、先の会社だけのものになるように、行に鍵をかける。
    """
    rows = session.execute(
        select(FileRef.id, Scan)
        .join(Scan, FileRef.scan_id == Scan.id)
        .where(FileRef.id.in_(splat_file_ids), IS_SHOWABLE, is_available_to(company))
        .order_by(Scan.id)
        .with_for_update(of=Scan)
    )
    scans = {file_id: scan for file_id, scan in rows}
    if len(scans) < len(splat_file_ids):
        raise HTTPException(404, "選んだスキャンが見つかりません。画面を読み込み直してください")
    return scans
