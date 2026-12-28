"""だれが、どの物件を見てよいか。

掲載中の物件は、ログインした人ならだれでも見られる。ほかの物件は、持ち主の会社だけが見られる。
内見用の URL から開いた人は、公開しているかに関係なく、その URL の物件だけを見られる。
"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import ColumnElement, and_, func, or_, select
from sqlalchemy.orm import Session

from app.authentication.roles import is_company
from app.companies.models import Company
from app.database import DatabaseSession
from app.properties.models import Property
from app.viewing.viewer import CurrentViewer, Viewer
from app.viewing_links.models import ViewingLink

IS_LISTED = and_(Property.published, Property.listed_at <= func.now())


def is_viewable_by(viewer: Viewer) -> ColumnElement[bool]:
    """Property と Company をつないだ問い合わせに付ける、見てよい物件だけに絞る条件。"""
    if isinstance(viewer, ViewingLink):
        return Property.id == viewer.property_id
    if is_company(viewer):
        return or_(IS_LISTED, Company.cognito_sub == viewer["sub"])
    return IS_LISTED


def is_owner(viewer: Viewer, chosen: Property, session: Session) -> bool:
    """物件を持つ会社の人か。"""
    if isinstance(viewer, ViewingLink):
        return False
    owner = session.get_one(Company, chosen.company_id)
    return is_company(viewer) and owner.cognito_sub == viewer["sub"]


def find_viewable_property(
    property_id: int, viewer: CurrentViewer, session: DatabaseSession
) -> Property:
    found = session.scalars(
        select(Property).join(Company).where(Property.id == property_id, is_viewable_by(viewer))
    ).one_or_none()
    if found is None:
        # 公開していない物件があることも知らせないように、無いときと同じ返事にする
        raise HTTPException(404, "この物件は、掲載が終わったか、まだ公開されていません")
    return found


# パスの {property_id} が指す物件。見てよい人でなければ、無いときと同じ 404 を返す
ViewableProperty = Annotated[Property, Depends(find_viewable_property)]
