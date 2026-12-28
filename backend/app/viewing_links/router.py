from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import select

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED
from app.properties.models import Property
from app.property_documents.ownership import OwnProperty
from app.viewing_links.issuing import disable_link, issue_link
from app.viewing_links.models import ViewingLink
from app.viewing_links.opened_link import OpenedLink
from app.viewing_links.schemas import OpenedViewingLink, ViewingLinkDetail

# URL から開いた人が、内見を始めるためのもの
visitor_router = APIRouter(responses=UNAUTHORIZED | NOT_FOUND)
# 不動産会社が、自分の物件の URL を発行し、無効にするためのもの
company_router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND)


@visitor_router.get("/opened-viewing-link", operation_id="getOpenedViewingLink")
def get_opened_viewing_link(link: OpenedLink) -> OpenedViewingLink:
    """パスワードを確かめて、どの物件の URL かを返す。"""
    return OpenedViewingLink.model_validate(link)


@company_router.get("/properties/{property_id}/viewing-links", operation_id="listViewingLinks")
def list_viewing_links(
    own_property: OwnProperty, session: DatabaseSession
) -> list[ViewingLinkDetail]:
    """発行した URL を、新しい順に返す。無効にしたものも入る。"""
    links = session.scalars(
        select(ViewingLink)
        .where(ViewingLink.property_id == own_property.id)
        .order_by(ViewingLink.id.desc())
    )
    return [ViewingLinkDetail.model_validate(link) for link in links]


@company_router.post(
    "/properties/{property_id}/viewing-links", operation_id="createViewingLink", status_code=201
)
def create_viewing_link(own_property: OwnProperty, session: DatabaseSession) -> ViewingLinkDetail:
    """URL とパスワードを発行する。公開していない物件にも発行できる。"""
    return ViewingLinkDetail.model_validate(issue_link(session, own_property))


def find_own_link(
    viewing_link_id: int, company: CurrentCompany, session: DatabaseSession
) -> ViewingLink:
    found = session.scalar(
        select(ViewingLink)
        .join(Property, ViewingLink.property_id == Property.id)
        .where(ViewingLink.id == viewing_link_id, Property.company_id == company.id)
    )
    if found is None:
        raise HTTPException(404, "内見用の URL が見つかりません")
    return found


@company_router.post("/viewing-links/{viewing_link_id}/disable", operation_id="disableViewingLink")
def disable_viewing_link(
    link: Annotated[ViewingLink, Depends(find_own_link)], session: DatabaseSession
) -> ViewingLinkDetail:
    """URL を使えなくする。元には戻せない。"""
    disable_link(session, link)
    return ViewingLinkDetail.model_validate(link)
