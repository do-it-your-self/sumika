from collections.abc import Sequence

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.authentication.access_token import verify_access_token
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.properties.models import PropertyScan
from app.properties.ownership import OwnPropertyScan
from app.rooms.models import Room
from app.rooms.room_viewpoint import choose_viewpoint, find_cameras
from app.rooms.schemas import RoomDetail, RoomInHouse, RoomShape
from app.viewing.default_scan import default_scan_of
from app.viewing.viewable_properties import ViewableProperty

# 内見する人が、部屋の名前を見て、部屋へ移るためのもの
viewing_router = APIRouter(
    prefix="/properties",
    dependencies=[Depends(verify_access_token)],
    responses=UNAUTHORIZED | NOT_FOUND,
)
# 不動産会社が、自分の物件の部屋を描くためのもの
company_router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND)


@viewing_router.get("/{property_id}/rooms", operation_id="listHouseRooms")
def list_house_rooms(chosen: ViewableProperty, session: DatabaseSession) -> list[RoomInHouse]:
    """選んだ物件で、最初に見せる家の部屋。"""
    shown = default_scan_of(chosen)
    rooms = _find_rooms(session, shown)
    if not rooms:
        return []
    cameras = find_cameras(session, shown.scan_id)
    return [
        RoomInHouse(
            **RoomDetail.model_validate(room).model_dump(),
            viewpoint=choose_viewpoint(room, cameras),
        )
        for room in rooms
    ]


@company_router.get("/property-scans/{property_scan_id}/rooms", operation_id="listDrawnRooms")
def list_drawn_rooms(own_scan: OwnPropertyScan, session: DatabaseSession) -> list[RoomDetail]:
    return [RoomDetail.model_validate(room) for room in _find_rooms(session, own_scan)]


@company_router.put("/property-scans/{property_scan_id}/rooms", operation_id="saveDrawnRooms")
def save_drawn_rooms(
    drawn: list[RoomShape], own_scan: OwnPropertyScan, session: DatabaseSession
) -> list[RoomDetail]:
    """部屋を、送られたものにすべて置き換える。"""
    # 続けて 2 回送られたときに、両方の部屋が残らないように、1 つずつ順に置き換える
    session.refresh(own_scan, with_for_update=True)
    session.execute(delete(Room).where(Room.property_scan_id == own_scan.id))
    rooms = [Room(property_scan_id=own_scan.id, **shape.model_dump()) for shape in drawn]
    session.add_all(rooms)
    session.commit()
    return [RoomDetail.model_validate(room) for room in rooms]


def _find_rooms(session: Session, property_scan: PropertyScan) -> Sequence[Room]:
    """描いた順に返す。"""
    return session.scalars(
        select(Room).where(Room.property_scan_id == property_scan.id).order_by(Room.id)
    ).all()
