"""ログイン中の会社の、物件に付いているスキャンだけを探す。"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.properties.models import Property, PropertyScan


def find_own_property_scan(
    property_scan_id: int, company: CurrentCompany, session: DatabaseSession
) -> PropertyScan:
    row = session.scalar(
        select(PropertyScan)
        .join(Property, PropertyScan.property_id == Property.id)
        .where(PropertyScan.id == property_scan_id, Property.company_id == company.id)
    )
    if row is None:
        raise HTTPException(404, "物件のスキャンが見つかりません")
    return row


# パスの {property_scan_id} が指すもの。ほかの会社のものは、無いものとして 404 を返す
OwnPropertyScan = Annotated[PropertyScan, Depends(find_own_property_scan)]
