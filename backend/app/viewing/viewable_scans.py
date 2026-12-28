"""だれが、どの家のスキャンと、その写真や物、事実を見てよいか。

見てよい物件に付いているものを見られる。会社は、写真を見て、物件に付けるスキャンを選ぶので、
自分の会社のものと、まだどの会社のものでもないものも見られる。
"""

from typing import Annotated, Any

from fastapi import Depends, HTTPException
from sqlalchemy import ColumnElement, Select, exists, or_, select
from sqlalchemy.orm import InstrumentedAttribute, Session, aliased

from app.authentication.roles import is_company
from app.companies.models import Company
from app.database import Base, DatabaseSession
from app.facts.models import Entity, Fact
from app.objects.models import SceneObject
from app.photos.models import Photo
from app.properties.models import Property, PropertyScan
from app.scans.models import Scan
from app.viewing.viewable_properties import is_viewable_by
from app.viewing.viewer import CurrentViewer, Viewer
from app.viewing_links.models import ViewingLink


def is_scan_viewable_by(viewer: Viewer, scan_id: InstrumentedAttribute[Any]) -> ColumnElement[bool]:
    """見てよいスキャンのものだけに絞る条件。scan_id は、スキャンを指す列。"""
    is_on_viewable_property = exists().where(
        PropertyScan.scan_id == scan_id,
        PropertyScan.property_id == Property.id,
        Property.company_id == Company.id,
        is_viewable_by(viewer),
    )
    if not isinstance(viewer, ViewingLink) and is_company(viewer):
        # 外側の問い合わせも scans を読むことがあるので、別の名前で引く
        scan = aliased(Scan)
        own_company = select(Company.id).where(Company.cognito_sub == viewer["sub"])
        is_available = exists().where(
            scan.id == scan_id, or_(scan.company_id.is_(None), scan.company_id.in_(own_company))
        )
        return or_(is_on_viewable_property, is_available)
    return is_on_viewable_property


def find_viewable_scan(key: str, viewer: CurrentViewer, session: DatabaseSession) -> Scan:
    query = select(Scan).where(Scan.key == key, is_scan_viewable_by(viewer, Scan.id))
    return _get_one(session, query, f"{key} というスキャンはありません")


def find_viewable_photo(photo_id: int, viewer: CurrentViewer, session: DatabaseSession) -> Photo:
    query = select(Photo).where(Photo.id == photo_id, is_scan_viewable_by(viewer, Photo.scan_id))
    return _get_one(session, query, f"ID {photo_id} の写真はありません")


def find_viewable_object(
    object_id: int, viewer: CurrentViewer, session: DatabaseSession
) -> SceneObject:
    query = select(SceneObject).where(
        SceneObject.id == object_id, is_scan_viewable_by(viewer, SceneObject.scan_id)
    )
    return _get_one(session, query, f"ID {object_id} の物はありません")


def find_viewable_entity(entity_id: int, viewer: CurrentViewer, session: DatabaseSession) -> Entity:
    query = select(Entity).where(
        Entity.id == entity_id, is_scan_viewable_by(viewer, Entity.scan_id)
    )
    return _get_one(session, query, f"ID {entity_id} の対象はありません")


def find_viewable_fact(fact_id: int, viewer: CurrentViewer, session: DatabaseSession) -> Fact:
    query = (
        select(Fact)
        .join(Entity, Fact.subject_entity_id == Entity.id)
        .where(Fact.id == fact_id, is_scan_viewable_by(viewer, Entity.scan_id))
    )
    return _get_one(session, query, f"ID {fact_id} の事実はありません")


def _get_one[Row: Base](session: Session, query: Select[tuple[Row]], missing: str) -> Row:
    row = session.scalars(query).one_or_none()
    if row is None:
        # 公開していない家があることも知らせないように、無いときと見てはいけないときを区別しない
        raise HTTPException(404, missing)
    return row


# パスの {key} や {photo_id} などが指すもの。見てよい人でなければ、無いときと同じ 404 を返す
ViewableScan = Annotated[Scan, Depends(find_viewable_scan)]
ViewablePhoto = Annotated[Photo, Depends(find_viewable_photo)]
ViewableObject = Annotated[SceneObject, Depends(find_viewable_object)]
ViewableEntity = Annotated[Entity, Depends(find_viewable_entity)]
ViewableFact = Annotated[Fact, Depends(find_viewable_fact)]
