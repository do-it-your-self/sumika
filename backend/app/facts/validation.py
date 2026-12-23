"""足す値が、事実の種類の制約（付けられる対象、単位、値の形）に合うかを確かめる。"""

import json
from typing import Annotated, Any

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    Strict,
    StrictInt,
    StrictStr,
    TypeAdapter,
    ValidationError,
)
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts.models import Entity, Fact
from app.kinds.models import FactKey

Number = Annotated[FiniteFloat, Strict()]
Vec3 = tuple[Number, Number, Number]


class Plane(BaseModel):
    model_config = ConfigDict(extra="forbid")

    normal: Vec3
    point: Vec3


class OrientedBox(BaseModel):
    """向き付きの箱。size は、axes の 3 つの向きに沿った長さ。"""

    model_config = ConfigDict(extra="forbid")

    center: Vec3
    axes: tuple[Vec3, Vec3, Vec3]
    size: Vec3


VALUE_SHAPES: dict[str, TypeAdapter[Any]] = {
    "number": TypeAdapter(Number),
    "text": TypeAdapter(StrictStr),
    "enum": TypeAdapter(StrictStr),
    "vec3": TypeAdapter(Vec3),
    "polygon_xz": TypeAdapter(Annotated[list[tuple[Number, Number]], Field(min_length=3)]),
    "plane": TypeAdapter(Plane),
    "oriented_box": TypeAdapter(OrientedBox),
    "ids": TypeAdapter(list[StrictInt]),
}


class InvalidFact(ValueError):
    """事実の種類の制約に合わない値。"""


def check_fact(session: Session, entity: Entity, fact: Fact) -> None:
    fact_key = session.get(FactKey, fact.key)
    if fact_key is None:
        raise InvalidFact(f"{fact.key} という事実の種類はありません")
    if entity.type not in fact_key.applies_to:
        raise InvalidFact(f"{fact.key} は {entity.type} には付けられません")
    if fact.unit != fact_key.unit:
        raise InvalidFact(f"{fact.key} の unit は {json.dumps(fact_key.unit)} です")
    try:
        VALUE_SHAPES[fact_key.value_type].validate_python(fact.value)
    except ValidationError as error:
        raise InvalidFact(f"{fact.key} の値が {fact_key.value_type} の形に合いません") from error
    if fact_key.value_type == "enum" and fact.value not in fact_key.values:
        raise InvalidFact(f"{fact.key} の値は {'、'.join(fact_key.values)} のどれかです")
    if fact_key.value_type == "ids":
        _check_ids_exist(session, entity, fact)


def _check_ids_exist(session: Session, entity: Entity, fact: Fact) -> None:
    known = session.scalars(
        select(Entity.id).where(Entity.id.in_(fact.value), Entity.scan_id == entity.scan_id)
    )
    unknown = set(fact.value) - set(known)
    if unknown:
        raise InvalidFact(f"{fact.key} の ID {sorted(unknown)} は、このスキャンにありません")
