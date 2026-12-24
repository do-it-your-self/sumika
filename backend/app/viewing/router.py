from fastapi import APIRouter, Depends
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.authentication.access_token import verify_access_token
from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.properties.models import Property, PropertyScan
from app.properties.schemas import PropertyDetail
from app.scans.models import FileRef, Scan
from app.scans.stored_files import find_local_file
from app.viewing.schemas import ViewingDetail
from app.viewing.start_viewpoint import find_start_viewpoint
from app.viewing.viewable_properties import IS_LISTED, ViewableProperty

# 内見は、ログインした人だけが使える
router = APIRouter(
    prefix="/properties", dependencies=[Depends(verify_access_token)], responses=UNAUTHORIZED
)


@router.get("", operation_id="listListedProperties")
def list_listed_properties(session: DatabaseSession) -> list[PropertyDetail]:
    """掲載中の物件を、新しく掲載した順に返す。"""
    properties = session.scalars(
        select(Property)
        .options(selectinload(Property.scans))
        .where(IS_LISTED)
        .order_by(Property.listed_at.desc(), Property.id.desc())
    )
    return [PropertyDetail.model_validate(row) for row in properties]


@router.get("/{property_id}/viewing", operation_id="getViewing", responses=NOT_FOUND)
def get_viewing(chosen: ViewableProperty, session: DatabaseSession) -> ViewingDetail:
    """選んだ物件の内見を始めるために要るもの。"""
    scan = session.get_one(Scan, _default_scan_of(chosen).scan_id)
    return ViewingDetail(
        property_name=chosen.name,
        scan_key=scan.key,
        start=find_start_viewpoint(session, scan.id),
    )


@router.get(
    "/{property_id}/splat",
    operation_id="getPropertySplat",
    response_class=FileResponse,
    responses={
        **NOT_FOUND,
        200: {
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            }
        },
        501: {"model": ErrorMessage, "description": "保存先がこのパソコンの外にある"},
    },
)
def get_property_splat(chosen: ViewableProperty, session: DatabaseSession) -> FileResponse:
    """選んだ物件で、最初に見せる家の Splat。"""
    splat = session.get_one(FileRef, _default_scan_of(chosen).splat_file_id)
    return FileResponse(
        find_local_file(splat),
        media_type="application/octet-stream",
        # 見てよい人かを、開くたびに確かめる。ブラウザーに残すと、次に使う人も取り出せる
        headers={"Cache-Control": "no-store"},
    )


def _default_scan_of(chosen: Property) -> PropertyScan:
    return next(scan for scan in chosen.scans if scan.is_default)
