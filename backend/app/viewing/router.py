from fastapi import APIRouter, Depends, Response
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.authentication.access_token import verify_access_token
from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED
from app.properties.models import Property
from app.properties.schemas import PropertyDetail
from app.scans.models import FileRef, Scan
from app.scans.schemas import FileLocation
from app.scans.stored_files import ScanStorage, find_scan_file_url, respond_with_scan_file
from app.viewing.default_scan import default_scan_of
from app.viewing.schemas import ViewingDetail
from app.viewing.start_viewpoint import find_start_viewpoint
from app.viewing.viewable_properties import IS_LISTED, ViewableProperty
from app.viewing.viewer import find_viewer

# 内見は、ログインした人と、内見用の URL から開いた人が使える
router = APIRouter(
    prefix="/properties", dependencies=[Depends(find_viewer)], responses=UNAUTHORIZED
)


# 一覧は、内見用の URL から開いた人には見せない
@router.get("", operation_id="listListedProperties", dependencies=[Depends(verify_access_token)])
def list_listed_properties(session: DatabaseSession) -> list[PropertyDetail]:
    """掲載中の物件を、新しく掲載した順に返す。"""
    properties = session.scalars(
        select(Property)
        .options(
            selectinload(Property.scans),
            selectinload(Property.images),
            selectinload(Property.categories),
        )
        .where(IS_LISTED)
        .order_by(Property.listed_at.desc(), Property.id.desc())
    )
    return [PropertyDetail.model_validate(row) for row in properties]


@router.get("/{property_id}/viewing", operation_id="getViewing", responses=NOT_FOUND)
def get_viewing(
    chosen: ViewableProperty, session: DatabaseSession, scan_storage: ScanStorage
) -> ViewingDetail:
    """選んだ物件の内見を始めるために要るもの。"""
    shown = default_scan_of(chosen)
    return ViewingDetail(
        property_name=chosen.name,
        scan_key=session.get_one(Scan, shown.scan_id).key,
        start=find_start_viewpoint(session, scan_storage, shown),
    )


@router.get(
    "/{property_id}/splat",
    operation_id="getPropertySplat",
    response_class=Response,
    responses={
        **NOT_FOUND,
        200: {
            "content": {
                "application/octet-stream": {"schema": {"type": "string", "format": "binary"}}
            }
        },
    },
)
def get_property_splat(
    chosen: ViewableProperty, session: DatabaseSession, storage: ScanStorage
) -> Response:
    """選んだ物件で、最初に見せる家の Splat。"""
    splat = session.get_one(FileRef, default_scan_of(chosen).splat_file_id)
    return respond_with_scan_file(storage, splat)


@router.get(
    "/{property_id}/splat-location", operation_id="getPropertySplatLocation", responses=NOT_FOUND
)
def get_property_splat_location(
    chosen: ViewableProperty, session: DatabaseSession, storage: ScanStorage
) -> FileLocation:
    """選んだ物件で、最初に見せる家の Splat の場所。"""
    splat = session.get_one(FileRef, default_scan_of(chosen).splat_file_id)
    return FileLocation(url=find_scan_file_url(storage, splat))
