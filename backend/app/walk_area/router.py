from fastapi import APIRouter

from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.property_documents.ownership import OwnProperty
from app.viewing.default_scan import default_scan_of
from app.viewing.start_viewpoint import find_indoor_floor_heights
from app.walk_area.schemas import WalkArea, WalkAreaDrawing

# 不動産会社が、自分の物件で最初に見せるスキャンに、歩ける範囲を描くためのもの
router = APIRouter(
    prefix="/companies/me/properties/{property_id}/walk-area",
    responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND,
)


@router.get("", operation_id="getWalkAreaDrawing")
def get_walk_area_drawing(own_property: OwnProperty, session: DatabaseSession) -> WalkAreaDrawing:
    shown = default_scan_of(own_property)
    return WalkAreaDrawing(
        property_name=own_property.name,
        floor_heights_m=sorted(find_indoor_floor_heights(session, shown.scan_id)),
        walk_area=shown.walk_area,
    )


@router.put("", operation_id="saveWalkArea")
def save_walk_area(
    drawn: WalkArea, own_property: OwnProperty, session: DatabaseSession
) -> WalkArea:
    """歩ける範囲と最初に立つ位置を、送られたものに置き換える。"""
    default_scan_of(own_property).walk_area = drawn.model_dump(mode="json")
    session.commit()
    return drawn
