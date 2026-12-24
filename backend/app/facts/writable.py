"""だれが、家の寸法などの値を書き込めるか。スキャンの持ち主の会社だけが書き込める。"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy.orm import Session

from app.companies.current_company import CurrentCompany
from app.companies.models import Company
from app.database import DatabaseSession
from app.facts.models import Entity, Fact
from app.scans.models import Scan
from app.viewing.viewable_scans import ViewableEntity, ViewableFact


def find_writable_entity(
    entity: ViewableEntity, company: CurrentCompany, session: DatabaseSession
) -> Entity:
    _require_owner(session, company, entity)
    return entity


def find_writable_fact(
    fact: ViewableFact, company: CurrentCompany, session: DatabaseSession
) -> Fact:
    _require_owner(session, company, session.get_one(Entity, fact.subject_entity_id))
    return fact


def _require_owner(session: Session, company: Company, entity: Entity) -> None:
    """持ち主の無いスキャンには、どの会社も書き込めない。"""
    if session.get_one(Scan, entity.scan_id).company_id != company.id:
        raise HTTPException(403, "この家の値を書き込めるのは、スキャンの持ち主の会社だけです")


# パスの {entity_id} や {fact_id} が指すもの。
# 見てよい人でなければ 404、見てよくても書き込めない人なら 403 を返す
WritableEntity = Annotated[Entity, Depends(find_writable_entity)]
WritableFact = Annotated[Fact, Depends(find_writable_fact)]
