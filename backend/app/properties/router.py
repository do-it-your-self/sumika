from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import selectinload

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.properties.editing import save_information
from app.properties.models import Property
from app.properties.publication import switch_publication
from app.properties.registration import register_property
from app.properties.schemas import (
    NewProperty,
    PropertyDetail,
    PropertyInformation,
    Publication,
    ShowableScan,
)
from app.properties.showable_scans import find_showable_scans
from app.property_documents.ownership import OwnProperty

# 不動産会社が、自分の物件を扱うためのもの
router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN)


@router.get("/properties", operation_id="listCompanyProperties")
def list_company_properties(
    company: CurrentCompany, session: DatabaseSession
) -> list[PropertyDetail]:
    """ログイン中の会社の物件を、新しく登録した順に返す。公開していないものも入る。"""
    properties = session.scalars(
        select(Property)
        .options(
            selectinload(Property.scans),
            selectinload(Property.images),
            selectinload(Property.categories),
        )
        .where(Property.company_id == company.id)
        .order_by(Property.id.desc())
    )
    return [PropertyDetail.model_validate(row) for row in properties]


@router.post("/properties", operation_id="createProperty", status_code=201, responses=NOT_FOUND)
def create_property(
    new: NewProperty, company: CurrentCompany, session: DatabaseSession
) -> PropertyDetail:
    """ログイン中の会社の物件を登録する。"""
    return PropertyDetail.model_validate(register_property(session, company, new))


@router.put(
    "/properties/{property_id}", operation_id="savePropertyInformation", responses=NOT_FOUND
)
def save_property_information(
    information: PropertyInformation, own_property: OwnProperty, session: DatabaseSession
) -> PropertyDetail:
    """登録が済んだ物件の情報を直す。公開と掲載を始める日時、スキャンは変えない。"""
    save_information(session, own_property, information)
    return PropertyDetail.model_validate(own_property)


@router.put(
    "/properties/{property_id}/publication", operation_id="savePublication", responses=NOT_FOUND
)
def save_publication(
    publication: Publication, own_property: OwnProperty, session: DatabaseSession
) -> PropertyDetail:
    """公開と非公開を切り替える。公開にすると、掲載を始める日時がまだ先でも、すぐに一覧に出る。"""
    switch_publication(session, own_property, publication.published)
    return PropertyDetail.model_validate(own_property)


@router.get("/showable-scans", operation_id="listShowableScans")
def list_showable_scans(company: CurrentCompany, session: DatabaseSession) -> list[ShowableScan]:
    """物件に付けられるスキャン。"""
    return find_showable_scans(session, company)
