from collections.abc import Sequence
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import delete, or_, select
from sqlalchemy.orm import Session

from app.database import DatabaseSession
from app.document_reading.page_images import (
    PDF,
    UnreadableFileError,
    count_pages,
)
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.floor_plans.models import FloorPlan
from app.floor_plans.schemas import (
    FloorPlanDrawing,
    PlacedFloorPlan,
    PlanCandidate,
    PlanPages,
)
from app.floor_plans.shown_plans import find_floor_plans
from app.floors.floor_heights import align_to_floor, find_floor_heights
from app.properties.models import Property
from app.property_documents.image_response import (
    IMAGE_RESPONSES,
    respond_with_image,
    respond_with_thumbnail,
)
from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.property_documents.ownership import OwnProperty
from app.scans.stored_files import ScanStorage
from app.uploads.storage import LocalFolder, S3Bucket, UploadStorage
from app.viewing.default_scan import default_scan_of
from app.viewing.viewable_properties import ViewableProperty
from app.viewing.viewer import find_viewer

# 内見する人に、会社が選んだ間取り図を見せるためのもの
viewing_router = APIRouter(
    prefix="/properties/{property_id}/map/floor-plans",
    dependencies=[Depends(find_viewer)],
    responses=UNAUTHORIZED | NOT_FOUND,
)
# 不動産会社が、自分の物件で最初に見せるスキャンに、間取り図を重ねるためのもの
company_router = APIRouter(
    prefix="/companies/me/properties/{property_id}/floor-plans",
    responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND,
)


@viewing_router.get(
    "/{floor_plan_id}/image",
    operation_id="getFloorPlanImage",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_floor_plan_image(
    floor_plan_id: int, chosen: ViewableProperty, session: DatabaseSession, storage: UploadStorage
) -> Response:
    """見せるのは、会社が間取り図に選んだページだけ。資料のほかのページは、ここからは見られない。"""
    for plan in find_floor_plans(session, default_scan_of(chosen)):
        if plan.id == floor_plan_id:
            return respond_with_image(storage, plan.file, plan.page_number)
    raise HTTPException(404, "間取り図が見つかりません")


@company_router.get("", operation_id="getFloorPlanDrawing")
def get_floor_plan_drawing(
    own_property: OwnProperty, session: DatabaseSession, scan_storage: ScanStorage
) -> FloorPlanDrawing:
    shown = default_scan_of(own_property)
    floor_heights = find_floor_heights(session, scan_storage, shown)
    return FloorPlanDrawing(
        building_floors=(own_property.overview or {}).get("building_floors"),
        floor_heights_m=floor_heights,
        candidates=[
            PlanCandidate(
                file_id=file.id,
                original_name=file.original_name,
                content_type=file.content_type,
            )
            for file in _find_candidates(session, own_property)
        ],
        floor_plans=[
            PlacedFloorPlan.model_validate(plan).model_copy(
                update={"floor_height_m": align_to_floor(floor_heights, plan.floor_height_m)}
            )
            for plan in find_floor_plans(session, shown)
        ],
    )


@company_router.put("", operation_id="saveFloorPlans")
def save_floor_plans(
    placed: list[PlacedFloorPlan],
    own_property: OwnProperty,
    session: DatabaseSession,
    storage: UploadStorage,
) -> list[PlacedFloorPlan]:
    """間取り図を、送られたものにすべて置き換える。"""
    files = {file.id: file for file in _find_candidates(session, own_property)}
    if any(plan.file_id not in files for plan in placed):
        raise HTTPException(404, "ファイルが、この物件の資料にありません")
    for plan in placed:
        # どのファイルにも 1 ページ目はあるので、ファイルを読むのは 2 ページ目からでよい
        if plan.page_number > 1 and plan.page_number > _count_pages(storage, files[plan.file_id]):
            raise HTTPException(404, "ページが、この資料にありません")
    shown = default_scan_of(own_property)
    # 続けて 2 回送られたときに、両方の間取り図が残らないように、1 つずつ順に置き換える
    session.refresh(shown, with_for_update=True)
    session.execute(delete(FloorPlan).where(FloorPlan.property_scan_id == shown.id))
    session.add_all(FloorPlan(property_scan_id=shown.id, **plan.model_dump()) for plan in placed)
    session.commit()
    return placed


@company_router.get(
    "/candidates/{file_id}/pages",
    operation_id="getPlanCandidatePages",
    responses={415: IMAGE_RESPONSES[415], 501: IMAGE_RESPONSES[501]},
)
def get_plan_candidate_pages(
    file_id: int, own_property: OwnProperty, session: DatabaseSession, storage: UploadStorage
) -> PlanPages:
    file = _find_candidate(session, own_property, file_id)
    return PlanPages(page_count=_count_pages(storage, file))


@company_router.get(
    "/candidates/{file_id}/image",
    operation_id="getPlanCandidateImage",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_plan_candidate_image(
    file_id: int,
    own_property: OwnProperty,
    session: DatabaseSession,
    storage: UploadStorage,
    page: Annotated[int, Query(ge=1)] = 1,
) -> Response:
    file = _find_candidate(session, own_property, file_id)
    return respond_with_image(storage, file, page)


@company_router.get(
    "/candidates/{file_id}/thumbnail",
    operation_id="getPlanCandidateThumbnail",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_plan_candidate_thumbnail(
    file_id: int,
    own_property: OwnProperty,
    session: DatabaseSession,
    storage: UploadStorage,
    page: Annotated[int, Query(ge=1)] = 1,
) -> Response:
    """間取り図を選ぶ一覧に並べる、小さい絵。"""
    file = _find_candidate(session, own_property, file_id)
    return respond_with_thumbnail(storage, file, page)


def _find_candidate(session: Session, own_property: Property, file_id: int) -> PropertyDocumentFile:
    for file in _find_candidates(session, own_property):
        if file.id == file_id:
            return file
    raise HTTPException(404, "ファイルが、この物件の資料にありません")


def _find_candidates(session: Session, own_property: Property) -> Sequence[PropertyDocumentFile]:
    """物件の資料に添えた画像と PDF。資料の画面と同じ順に並べる。"""
    return session.scalars(
        select(PropertyDocumentFile)
        .join(PropertyDocument, PropertyDocumentFile.document_id == PropertyDocument.id)
        .where(
            PropertyDocument.property_id == own_property.id,
            or_(
                PropertyDocumentFile.content_type.startswith("image/"),
                PropertyDocumentFile.content_type == PDF,
            ),
        )
        .order_by(PropertyDocument.id, PropertyDocumentFile.position, PropertyDocumentFile.id)
    ).all()


def _count_pages(storage: LocalFolder | S3Bucket, file: PropertyDocumentFile) -> int:
    if file.content_type != PDF:
        return 1
    if file.storage_root.location != storage.location:
        raise HTTPException(501, "このファイルは、ほかの保存先にあるので返せません")
    try:
        return count_pages(storage.read(file.path), file.content_type)
    except UnreadableFileError as error:
        raise HTTPException(415, "ファイルが壊れていて、開けません") from error
