from fastapi import APIRouter
from sqlalchemy import select

from app.authentication.access_token import AccessTokenClaims
from app.database import DatabaseSession
from app.errors import NOT_FOUND
from app.scans.details import describe_scan
from app.scans.models import Scan
from app.scans.schemas import ScanDetail, ScanSummary
from app.viewing.viewable_scans import ViewableScan, is_scan_viewable_by

router = APIRouter()


@router.get("/scans", operation_id="listScans")
def list_scans(claims: AccessTokenClaims, session: DatabaseSession) -> list[ScanSummary]:
    """見てよいスキャンの一覧。"""
    scans = session.scalars(
        select(Scan).where(is_scan_viewable_by(claims, Scan.id)).order_by(Scan.id)
    )
    return [ScanSummary.model_validate(scan) for scan in scans]


@router.get("/scans/{key}", operation_id="getScan", responses=NOT_FOUND)
def get_scan(scan: ViewableScan, session: DatabaseSession) -> ScanDetail:
    """スキャン 1 つと、その座標の値。"""
    return describe_scan(session, scan)
