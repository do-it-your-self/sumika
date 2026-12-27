"""見本の家を見せる物件を、DB に入れる。"""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property, PropertyScan
from app.scans.models import FileRef, Scan
from tests.sample_scan import save

NOW = datetime.now(UTC)
LISTED = {"published": True, "listed_at": NOW - timedelta(days=1)}
NOT_LISTED_YET = {"published": True, "listed_at": NOW + timedelta(days=1)}
UNPUBLISHED = {"published": False, "listed_at": NOW - timedelta(days=1)}


def property_scan(session: Session, scan: Scan, is_default: bool = True) -> PropertyScan:
    splat = session.scalars(
        select(FileRef).where(FileRef.scan_id == scan.id, FileRef.role == "splat")
    ).one()
    return PropertyScan(
        scan_id=scan.id, splat_file_id=splat.id, label=scan.name, is_default=is_default
    )


def save_property(
    session: Session, owner: Company, scans: list[PropertyScan], **changes: Any
) -> Property:
    columns = {
        "name": "見本レジデンス 101",
        "address": "見本県見本市 1-2-3",
        "deal_type": "rent",
        "price_yen": 98000,
        "layout": "2LDK",
        "floor_area_m2": 64.8,
    }
    # 登録の API と同じく、最初に付けた会社をスキャンの持ち主にする
    for property_scan in scans:
        scan = session.get_one(Scan, property_scan.scan_id)
        scan.company_id = scan.company_id or owner.id
    saved = save(
        session, Property(company_id=owner.id, scans=scans, **(columns | LISTED | changes))
    )
    session.commit()
    return saved
