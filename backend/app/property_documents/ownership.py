"""ログイン中の会社の、物件と資料だけを探す。ほかの会社のものは、無いものとして 404 を返す。"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.properties.models import Property
from app.property_documents.models import PropertyDocument


def find_own_property(
    property_id: int, company: CurrentCompany, session: DatabaseSession
) -> Property:
    row = session.scalar(
        select(Property).where(Property.id == property_id, Property.company_id == company.id)
    )
    if row is None:
        raise HTTPException(404, "物件が見つかりません")
    return row


def find_own_document(
    document_id: int, company: CurrentCompany, session: DatabaseSession
) -> PropertyDocument:
    row = session.scalar(
        select(PropertyDocument)
        .join(Property, PropertyDocument.property_id == Property.id)
        .where(PropertyDocument.id == document_id, Property.company_id == company.id)
    )
    if row is None:
        raise HTTPException(404, "資料が見つかりません")
    return row


OwnProperty = Annotated[Property, Depends(find_own_property)]
OwnDocument = Annotated[PropertyDocument, Depends(find_own_document)]
