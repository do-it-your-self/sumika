from fastapi import APIRouter
from sqlalchemy import select

from app.database import DatabaseSession
from app.kinds.models import FactKey, RelationKind
from app.kinds.schemas import FactKeyDetail, RelationKindDetail

router = APIRouter()


@router.get("/fact-keys", operation_id="listFactKeys")
def list_fact_keys(session: DatabaseSession) -> list[FactKeyDetail]:
    """事実の種類の一覧。"""
    rows = session.scalars(select(FactKey).order_by(FactKey.key))
    return [FactKeyDetail.model_validate(row) for row in rows]


@router.get("/relation-kinds", operation_id="listRelationKinds")
def list_relation_kinds(session: DatabaseSession) -> list[RelationKindDetail]:
    """関係の種類の一覧。"""
    rows = session.scalars(select(RelationKind).order_by(RelationKind.kind))
    return [RelationKindDetail.model_validate(row) for row in rows]
