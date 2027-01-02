"""会社が、3DGS から判定した階を直す。"""

from fastapi import APIRouter, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.floor_plans.models import FloorPlan
from app.floors.floor_heights import find_floor_heights, find_same_floor
from app.floors.schemas import EditedFloors, Floor
from app.properties.models import PropertyScan
from app.property_documents.ownership import OwnProperty
from app.rooms.models import Room
from app.scans.stored_files import ScanStorage
from app.viewing.default_scan import default_scan_of

router = APIRouter(
    prefix="/companies/me/properties/{property_id}/floors",
    responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND,
)


@router.get("", operation_id="getFloors")
def get_floors(
    own_property: OwnProperty, session: DatabaseSession, scan_storage: ScanStorage
) -> list[Floor]:
    shown = default_scan_of(own_property)
    return _describe_floors(session, shown, find_floor_heights(session, scan_storage, shown))


@router.put(
    "",
    operation_id="saveFloors",
    responses={409: {"model": ErrorMessage, "description": "直す前の階が、もう無い"}},
)
def save_floors(
    edited: EditedFloors,
    own_property: OwnProperty,
    session: DatabaseSession,
    scan_storage: ScanStorage,
) -> list[Floor]:
    """階を、送られたものにすべて置き換える。

    高さを直した階の間取り図と部屋は、新しい高さに付け替える。無くした階のものは消す。
    """
    shown = default_scan_of(own_property)
    # 判定して保存するときに commit するので、行をロックする前に済ませる
    find_floor_heights(session, scan_storage, shown)
    # 間取り図や部屋の保存と重なっても、付け替える前の高さで残らないように、1 つずつ順に行う
    session.refresh(shown, with_for_update=True)
    current = shown.floor_heights_m or []
    moved = {
        floor.previous_height_m: floor.height_m
        for floor in edited
        if floor.previous_height_m is not None
    }
    if not moved.keys() <= set(current):
        raise HTTPException(409, "ほかの画面で階が直されています。画面を読み込み直してください")
    for row in _find_saved(session, shown):
        floor = find_same_floor(current, row.floor_height_m)
        if floor is None:
            continue
        if floor in moved:
            row.floor_height_m = moved[floor]
        else:
            session.delete(row)
    shown.floor_heights_m = sorted(floor.height_m for floor in edited)
    session.commit()
    return _describe_floors(session, shown, shown.floor_heights_m)


def _describe_floors(session: Session, shown: PropertyScan, heights: list[float]) -> list[Floor]:
    saved = [
        (type(row), find_same_floor(heights, row.floor_height_m))
        for row in _find_saved(session, shown)
    ]
    return [
        Floor(
            height_m=height,
            has_floor_plan=(FloorPlan, height) in saved,
            room_count=saved.count((Room, height)),
        )
        for height in heights
    ]


def _find_saved(session: Session, shown: PropertyScan) -> list[FloorPlan | Room]:
    return [
        *session.scalars(select(FloorPlan).where(FloorPlan.property_scan_id == shown.id)),
        *session.scalars(select(Room).where(Room.property_scan_id == shown.id)),
    ]
