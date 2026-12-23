from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import select

from app.database import DatabaseSession
from app.errors import NOT_FOUND, ErrorMessage, get_or_404
from app.facts.adoption import add_fact, adopt_fact
from app.facts.models import Entity, Fact
from app.facts.schemas import FactDetail, NewFact
from app.facts.validation import MAX_DEPTH, InvalidFact, check_fact, is_too_deep

router = APIRouter()


@router.get("/entities/{entity_id}/facts", operation_id="listEntityFacts", responses=NOT_FOUND)
def list_entity_facts(
    entity_id: int,
    session: DatabaseSession,
    include_all: Annotated[
        bool, Query(alias="all", description="候補や、置き換え済みの値も返す")
    ] = False,
) -> list[FactDetail]:
    """対象の事実の一覧。ふつうは採用中の値だけを返す。"""
    get_or_404(session, Entity, entity_id)
    query = select(Fact).where(Fact.subject_entity_id == entity_id).order_by(Fact.key, Fact.id)
    if not include_all:
        query = query.where(Fact.status == "adopted")
    return [FactDetail.model_validate(fact) for fact in session.scalars(query)]


@router.post(
    "/entities/{entity_id}/facts",
    status_code=201,
    operation_id="addEntityFact",
    responses={
        **NOT_FOUND,
        400: {"model": ErrorMessage, "description": "事実の種類の制約に合わない"},
    },
)
def add_entity_fact(entity_id: int, new_fact: NewFact, session: DatabaseSession) -> FactDetail:
    """人が入れた値や、AI が推定した値を足す。採用にするかは、出どころの順で決まる。"""
    _refuse_deep_values(new_fact)
    entity = get_or_404(session, Entity, entity_id)
    fact = Fact(subject_entity_id=entity_id, created_at=datetime.now(UTC), **new_fact.model_dump())
    try:
        check_fact(session, entity, fact)
    except InvalidFact as error:
        raise HTTPException(400, str(error)) from error
    add_fact(session, fact)
    session.commit()
    return FactDetail.model_validate(fact)


@router.post("/facts/{fact_id}/adopt", operation_id="adoptFact", responses=NOT_FOUND)
def adopt(fact_id: int, session: DatabaseSession) -> FactDetail:
    """その値を採用にする。前に採用していた値は候補に戻る。"""
    fact = get_or_404(session, Fact, fact_id)
    adopt_fact(session, fact)
    session.commit()
    return FactDetail.model_validate(fact)


def _refuse_deep_values(new_fact: NewFact) -> None:
    """入れ子の深すぎる値を断る。保存すると、値を返す API が応答を作れなくなる。

    形は、FastAPI が返す 422 にそろえる。元の値は、応答に載せられないので入れない。
    """
    for name, value in new_fact:
        if is_too_deep(value):
            message = f"入れ子は {MAX_DEPTH} 段までです"
            detail = {"type": "value_error", "loc": ["body", name], "msg": message}
            raise HTTPException(422, [detail])
