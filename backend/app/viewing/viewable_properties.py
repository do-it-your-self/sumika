"""だれが、どの物件を見てよいか。

掲載中の物件は、ログインした人ならだれでも見られる。ほかの物件は、持ち主の会社だけが見られる。
"""

from typing import Annotated, Any

from fastapi import Depends, HTTPException
from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.authentication.access_token import AccessTokenClaims
from app.authentication.roles import is_company
from app.companies.models import Company
from app.database import DatabaseSession
from app.properties.models import Property

IS_LISTED = and_(Property.published, Property.listed_at <= func.now())


def is_viewable_by(claims: dict[str, Any]) -> ColumnElement[bool]:
    """Property と Company をつないだ問い合わせに付ける、見てよい物件だけに絞る条件。"""
    if is_company(claims):
        return or_(IS_LISTED, Company.cognito_sub == claims["sub"])
    return IS_LISTED


def is_owner(claims: dict[str, Any], chosen: Property, session: Session) -> bool:
    """物件を持つ会社の人か。"""
    owner = session.get_one(Company, chosen.company_id)
    return is_company(claims) and owner.cognito_sub == claims["sub"]


def find_viewable_property(
    property_id: int, claims: AccessTokenClaims, session: DatabaseSession
) -> Property:
    found = session.scalars(
        select(Property).join(Company).where(Property.id == property_id, is_viewable_by(claims))
    ).one_or_none()
    if found is None:
        # 公開していない物件があることも知らせないように、無いときと同じ返事にする
        raise HTTPException(404, "この物件は、掲載が終わったか、まだ公開されていません")
    return found


# パスの {property_id} が指す物件。見てよい人でなければ、無いときと同じ 404 を返す
ViewableProperty = Annotated[Property, Depends(find_viewable_property)]
