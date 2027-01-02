"""物件の階。どの階かは、床の高さ（メートル）で表す。"""

from collections.abc import Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts.adoption import adopted_facts
from app.properties.models import PropertyScan
from app.scene.models import Level

# 床の高さの差がこれ（メートル）より小さければ、同じ階とみなす
SAME_FLOOR_RANGE = 0.5


def find_floor_heights(session: Session, shown: PropertyScan) -> list[float]:
    """低い順に返す。会社が直していなければ、スキャンから判定した階を使う。"""
    if shown.floor_heights_m is not None:
        return shown.floor_heights_m
    return sorted(_find_measured_heights(session, shown.scan_id))


def find_same_floor(floor_heights: Sequence[float], height: float) -> float | None:
    """height と同じ階とみなせる、一番近い階。"""
    near = [floor for floor in floor_heights if abs(floor - height) < SAME_FLOOR_RANGE]
    return min(near, key=lambda floor: abs(floor - height), default=None)


def align_to_floor(floor_heights: Sequence[float], height: float) -> float:
    """保存してある間取り図や部屋の高さを、今の階の高さにそろえる。どの階でもなければ、変えない。"""
    same = find_same_floor(floor_heights, height)
    if same is None:
        return height
    return same


def _find_measured_heights(session: Session, scan_id: int) -> list[float]:
    levels = session.scalars(select(Level.entity_id).where(Level.scan_id == scan_id)).all()
    return [
        facts["level.height_m"].value
        for facts in adopted_facts(session, levels).values()
        if "level.height_m" in facts
        and "level.kind" in facts
        and facts["level.kind"].value == "indoor_floor"
    ]
