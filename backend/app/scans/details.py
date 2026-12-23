"""スキャンを、採用中の値と合わせて応答の形にまとめる。"""

from sqlalchemy.orm import Session

from app.facts.adoption import adopted_facts
from app.scans.models import Scan
from app.scans.schemas import ScanDetail, ScanSummary


def describe_scan(session: Session, scan: Scan) -> ScanDetail:
    summary = ScanSummary.model_validate(scan)
    facts = adopted_facts(session, [scan.entity_id])
    return ScanDetail(
        **summary.model_dump(),
        colmap_to_viewer=scan.colmap_to_viewer,
        facts=facts[scan.entity_id],
    )
