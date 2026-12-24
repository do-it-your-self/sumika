from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, ErrorMessage
from app.facts.adoption import add_fact, adopt_fact
from app.facts.models import Fact
from app.facts.schemas import FactDetail, NewFact
from app.facts.validation import InvalidFact, check_fact
from app.facts.writable import WritableEntity, WritableFact
from app.viewing.viewable_scans import ViewableEntity

router = APIRouter()


@router.get("/entities/{entity_id}/facts", operation_id="listEntityFacts", responses=NOT_FOUND)
def list_entity_facts(
    entity: ViewableEntity,
    session: DatabaseSession,
    include_all: Annotated[
        bool, Query(alias="all", description="候補や、置き換え済みの値も返す")
    ] = False,
) -> list[FactDetail]:
    """対象の事実の一覧。ふつうは採用中の値だけを返す。"""
    query = select(Fact).where(Fact.subject_entity_id == entity.id).order_by(Fact.key, Fact.id)
    if not include_all:
        query = query.where(Fact.status == "adopted")
    return [FactDetail.model_validate(fact) for fact in session.scalars(query)]


@router.post(
    "/entities/{entity_id}/facts",
    status_code=201,
    operation_id="addEntityFact",
    responses={
        **NOT_FOUND,
        **FORBIDDEN,
        400: {"model": ErrorMessage, "description": "事実の種類の制約に合わない"},
    },
)
def add_entity_fact(
    entity: WritableEntity, new_fact: NewFact, session: DatabaseSession
) -> FactDetail:
    """人が入れた値や、AI が推定した値を足す。採用にするかは、出どころの順で決まる。"""
    fact = Fact(subject_entity_id=entity.id, created_at=datetime.now(UTC), **new_fact.model_dump())
    try:
        check_fact(session, entity, fact)
    except InvalidFact as error:
        raise HTTPException(400, str(error)) from error
    add_fact(session, fact)
    session.commit()
    return FactDetail.model_validate(fact)


@router.post("/facts/{fact_id}/adopt", operation_id="adoptFact", responses=NOT_FOUND | FORBIDDEN)
def adopt(fact: WritableFact, session: DatabaseSession) -> FactDetail:
    """その値を採用にする。前に採用していた値は候補に戻る。"""
    adopt_fact(session, fact)
    session.commit()
    return FactDetail.model_validate(fact)
