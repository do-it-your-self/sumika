"""だれが、どの家のスキャンと写真を見てよいか。

見てよい物件に付いているものを見られる。まだどの物件にも付いていないものは、会社だけが見られる。
会社は、写真を見て、物件に付けるスキャンを選ぶため。
"""

from typing import Annotated, Any

from fastapi import Depends, HTTPException
from sqlalchemy import ColumnElement, exists, or_, select
from sqlalchemy.orm import InstrumentedAttribute

from app.authentication.access_token import AccessTokenClaims
from app.authentication.roles import is_company
from app.companies.models import Company
from app.database import DatabaseSession
from app.photos.models import Photo
from app.properties.models import Property, PropertyScan
from app.scans.models import Scan
from app.viewing.viewable_properties import is_viewable_by


def find_viewable_scan(key: str, claims: AccessTokenClaims, session: DatabaseSession) -> Scan:
    scan = session.scalars(
        select(Scan).where(Scan.key == key, _is_scan_viewable(claims, Scan.id))
    ).one_or_none()
    if scan is None:
        # 公開していない家があることも知らせないように、無いときと同じ返事にする
        raise HTTPException(404, f"{key} というスキャンはありません")
    return scan


def find_viewable_photo(
    photo_id: int, claims: AccessTokenClaims, session: DatabaseSession
) -> Photo:
    photo = session.scalars(
        select(Photo).where(Photo.id == photo_id, _is_scan_viewable(claims, Photo.scan_id))
    ).one_or_none()
    if photo is None:
        raise HTTPException(404, f"ID {photo_id} の写真はありません")
    return photo


def _is_scan_viewable(
    claims: dict[str, Any], scan_id: InstrumentedAttribute[int]
) -> ColumnElement[bool]:
    is_on_viewable_property = exists().where(
        PropertyScan.scan_id == scan_id,
        PropertyScan.property_id == Property.id,
        Property.company_id == Company.id,
        is_viewable_by(claims),
    )
    if is_company(claims):
        return or_(is_on_viewable_property, ~exists().where(PropertyScan.scan_id == scan_id))
    return is_on_viewable_property


# パスの {key} や {photo_id} が指すもの。見てよい人でなければ、無いときと同じ 404 を返す
ViewableScan = Annotated[Scan, Depends(find_viewable_scan)]
ViewablePhoto = Annotated[Photo, Depends(find_viewable_photo)]
