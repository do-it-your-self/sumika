from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.floor_plans.models import FloorPlan
from app.properties.models import PropertyScan


def find_floor_plans(session: Session, property_scan: PropertyScan) -> Sequence[FloorPlan]:
    return session.scalars(
        select(FloorPlan)
        .where(FloorPlan.property_scan_id == property_scan.id)
        .order_by(FloorPlan.id)
    ).all()
