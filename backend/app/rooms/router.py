from collections.abc import Sequence

from fastapi import APIRouter, Depends
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.floor_plans.schemas import FloorPlanInHouse
from app.floor_plans.shown_plans import find_floor_plans
from app.floors.floor_heights import align_to_floor, find_floor_heights
from app.properties.models import PropertyScan
from app.property_documents.ownership import OwnProperty
from app.rooms.models import Room
from app.rooms.room_viewpoint import choose_viewpoint, find_cameras
from app.rooms.schemas import HouseMap, RoomDrawing, RoomInHouse, RoomShape
from app.scans.stored_files import ScanStorage
from app.viewing.default_scan import default_scan_of
from app.viewing.viewable_properties import ViewableProperty
from app.viewing.viewer import find_viewer

# 内見する人が、今いる所を知り、部屋へ移るための地図
viewing_router = APIRouter(
    prefix="/properties/{property_id}/map",
    dependencies=[Depends(find_viewer)],
    responses=UNAUTHORIZED | NOT_FOUND,
)
# 不動産会社が、自分の物件で最初に見せるスキャンに、部屋を描くためのもの
company_router = APIRouter(
    prefix="/companies/me/properties/{property_id}/rooms",
    responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND,
)


@viewing_router.get("", operation_id="getHouseMap")
def get_house_map(
    chosen: ViewableProperty, session: DatabaseSession, scan_storage: ScanStorage
) -> HouseMap:
    """選んだ物件で、最初に見せる家の地図。"""
    shown = default_scan_of(chosen)
    floor_heights = find_floor_heights(session, scan_storage, shown)
    return HouseMap(
        floor_heights_m=floor_heights,
        floor_plans=[
            FloorPlanInHouse.model_validate(plan).model_copy(
                update={"floor_height_m": align_to_floor(floor_heights, plan.floor_height_m)}
            )
            for plan in find_floor_plans(session, shown)
        ],
        rooms=_rooms_to_enter(session, shown, floor_heights),
    )


def _rooms_to_enter(
    session: Session, shown: PropertyScan, floor_heights: Sequence[float]
) -> list[RoomInHouse]:
    rooms = _find_rooms(session, shown)
    if not rooms:
        return []
    cameras = find_cameras(session, shown.scan_id)
    return [
        RoomInHouse(
            **_shape_of(room, floor_heights).model_dump(),
            id=room.id,
            viewpoint=choose_viewpoint(room, cameras),
        )
        for room in rooms
    ]


@company_router.get("", operation_id="getRoomDrawing")
def get_room_drawing(
    own_property: OwnProperty, session: DatabaseSession, scan_storage: ScanStorage
) -> RoomDrawing:
    shown = default_scan_of(own_property)
    floor_heights = find_floor_heights(session, scan_storage, shown)
    return RoomDrawing(
        rooms=[_shape_of(room, floor_heights) for room in _find_rooms(session, shown)],
    )


@company_router.put("", operation_id="saveDrawnRooms")
def save_drawn_rooms(
    drawn: list[RoomShape], own_property: OwnProperty, session: DatabaseSession
) -> list[RoomShape]:
    """部屋を、送られたものにすべて置き換える。"""
    shown = default_scan_of(own_property)
    # 続けて 2 回送られたときに、両方の部屋が残らないように、1 つずつ順に置き換える
    session.refresh(shown, with_for_update=True)
    session.execute(delete(Room).where(Room.property_scan_id == shown.id))
    session.add_all(Room(property_scan_id=shown.id, **shape.model_dump()) for shape in drawn)
    session.commit()
    return drawn


def _shape_of(room: Room, floor_heights: Sequence[float]) -> RoomShape:
    floor_height = align_to_floor(floor_heights, room.floor_height_m)
    return RoomShape.model_validate(room).model_copy(update={"floor_height_m": floor_height})


def _find_rooms(session: Session, property_scan: PropertyScan) -> Sequence[Room]:
    """描いた順に返す。"""
    return session.scalars(
        select(Room).where(Room.property_scan_id == property_scan.id).order_by(Room.id)
    ).all()
