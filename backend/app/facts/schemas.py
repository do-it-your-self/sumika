from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.facts.validation import refuse_deep_value

FactSource = Literal["measured_3dgs", "human_input", "ai_estimate"]
FactStatus = Literal["adopted", "candidate", "rejected", "superseded"]


class FactValue(BaseModel):
    """採用中の値と、読むのに要る情報。求め方や候補の値は、対象の事実の一覧で取れる。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    value: Annotated[Any, Field(description="形は、事実の種類の value_type で決まる")]
    unit: str | None
    frame: Annotated[str | None, Field(description="位置や向きの値の、座標の決め方")]
    source: FactSource
    uncertainty: dict[str, Any] | None


AdoptedFacts = Annotated[dict[str, FactValue], Field(description="採用中の値。事実の種類で引く")]


class FactDetail(FactValue):
    """事実 1 件。"""

    subject_entity_id: int
    key: str
    method: Annotated[dict[str, Any], Field(description="求め方")]
    evidence: Annotated[list[Any] | None, Field(description="根拠")]
    status: FactStatus
    created_at: datetime
    created_by: str
    supersedes_id: Annotated[int | None, Field(description="この値で置き換えた事実")]


class NewFact(BaseModel):
    """足す値。3DGS から測った値は、スキャンの読み込みで入るので受け取らない。"""

    model_config = ConfigDict(extra="forbid")

    key: str
    value: Any
    unit: Annotated[str | None, Field(description="事実の種類の単位と同じもの")] = None
    frame: str | None = None
    source: Literal["human_input", "ai_estimate"]
    method: Annotated[
        dict[str, Any],
        Field(description="求め方。tool が同じ値をもう一度足すと、前の値を置き換える"),
    ]
    uncertainty: dict[str, Any] | None = None
    evidence: list[Any] | None = None
    created_by: str

    _refuse_deep_value = field_validator("*")(refuse_deep_value)
