from fastapi import APIRouter
from sqlalchemy import select

from app.database import DatabaseSession
from app.errors import NOT_FOUND
from app.scans.details import describe_scan
from app.scans.lookup import RequestedScan
from app.scans.models import Scan
from app.scans.schemas import ScanDetail, ScanSummary

router = APIRouter()


@router.get("/scans", operation_id="listScans")
def list_scans(session: DatabaseSession) -> list[ScanSummary]:
    """スキャンの一覧。"""
    scans = session.scalars(select(Scan).order_by(Scan.id))
    return [ScanSummary.model_validate(scan) for scan in scans]


@router.get("/scans/{key}", operation_id="getScan", responses=NOT_FOUND)
def get_scan(scan: RequestedScan, session: DatabaseSession) -> ScanDetail:
    """スキャン 1 つと、その座標の値。"""
    return describe_scan(session, scan)
