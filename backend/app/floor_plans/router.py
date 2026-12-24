from collections.abc import Sequence

from fastapi import APIRouter, Depends, HTTPException, Response
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.authentication.access_token import verify_access_token
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.floor_plans.models import FloorPlan
from app.floor_plans.schemas import FloorPlanDrawing, PlacedFloorPlan, PlanCandidate
from app.floor_plans.shown_plans import find_floor_plans
from app.properties.models import Property
from app.property_documents.image_response import IMAGE_RESPONSES, respond_with_image
from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.property_documents.ownership import OwnProperty
from app.uploads.storage import UploadStorage
from app.viewing.default_scan import default_scan_of
from app.viewing.start_viewpoint import find_indoor_floor_heights
from app.viewing.viewable_properties import ViewableProperty

# 内見する人に、会社が選んだ間取り図を見せるためのもの
viewing_router = APIRouter(
    prefix="/properties/{property_id}/map/floor-plans",
    dependencies=[Depends(verify_access_token)],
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
    """見せるのは、会社が間取り図に選んだ画像だけ。資料のほかの画像は、ここからは見られない。"""
    for plan in find_floor_plans(session, default_scan_of(chosen)):
        if plan.id == floor_plan_id:
            return respond_with_image(storage, plan.file)
    raise HTTPException(404, "間取り図が見つかりません")


@company_router.get("", operation_id="getFloorPlanDrawing")
def get_floor_plan_drawing(own_property: OwnProperty, session: DatabaseSession) -> FloorPlanDrawing:
    shown = default_scan_of(own_property)
    return FloorPlanDrawing(
        floor_heights_m=sorted(find_indoor_floor_heights(session, shown.scan_id)),
        candidates=[
            PlanCandidate(file_id=file.id, original_name=file.original_name)
            for file in _find_images(session, own_property)
        ],
        floor_plans=[
            PlacedFloorPlan.model_validate(plan) for plan in find_floor_plans(session, shown)
        ],
    )


@company_router.put("", operation_id="saveFloorPlans")
def save_floor_plans(
    placed: list[PlacedFloorPlan], own_property: OwnProperty, session: DatabaseSession
) -> list[PlacedFloorPlan]:
    """間取り図を、送られたものにすべて置き換える。"""
    images = {file.id for file in _find_images(session, own_property)}
    if any(plan.file_id not in images for plan in placed):
        raise HTTPException(404, "画像が、この物件の資料にありません")
    shown = default_scan_of(own_property)
    # 続けて 2 回送られたときに、両方の間取り図が残らないように、1 つずつ順に置き換える
    session.refresh(shown, with_for_update=True)
    session.execute(delete(FloorPlan).where(FloorPlan.property_scan_id == shown.id))
    session.add_all(FloorPlan(property_scan_id=shown.id, **plan.model_dump()) for plan in placed)
    session.commit()
    return placed


@company_router.get(
    "/candidates/{file_id}/image",
    operation_id="getPlanCandidateImage",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_plan_candidate_image(
    file_id: int, own_property: OwnProperty, session: DatabaseSession, storage: UploadStorage
) -> Response:
    for file in _find_images(session, own_property):
        if file.id == file_id:
            return respond_with_image(storage, file)
    raise HTTPException(404, "画像が、この物件の資料にありません")


def _find_images(session: Session, own_property: Property) -> Sequence[PropertyDocumentFile]:
    """物件の資料に添えた画像。資料の画面と同じ順に並べる。"""
    return session.scalars(
        select(PropertyDocumentFile)
        .join(PropertyDocument, PropertyDocumentFile.document_id == PropertyDocument.id)
        .where(
            PropertyDocument.property_id == own_property.id,
            PropertyDocumentFile.content_type.startswith("image/"),
        )
        .order_by(PropertyDocument.id, PropertyDocumentFile.position, PropertyDocumentFile.id)
    ).all()
