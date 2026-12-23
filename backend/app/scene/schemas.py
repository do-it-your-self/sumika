from typing import Annotated, Literal

from pydantic import BaseModel, Field

from app.facts.schemas import AdoptedFacts
from app.kinds.schemas import EntityType
from app.objects.schemas import LabelDetail
from app.scans.schemas import ScanDetail

SceneRef = Annotated[str | None, Field(description="シーンの中の名前。opening:12 など")]


class LevelInScene(BaseModel):
    """床の段。外の地面や、各階の床。"""

    id: int
    entity_id: int
    ref: SceneRef
    facts: AdoptedFacts


class RelationTarget(BaseModel):
    """関係の相手。object_id と label は、相手が物のときだけ入る。"""

    entity_id: int
    type: EntityType
    ref: SceneRef
    object_id: int | None
    label: LabelDetail | None


class RelationInScene(BaseModel):
    """窓やドアから見た、ほかのものとの関係。"""

    kind: Annotated[str, Field(description="関係の種類")]
    target: RelationTarget
    facts: AdoptedFacts


class OpeningInScene(BaseModel):
    """窓やドアと、その値、ほかのものとの関係。"""

    id: int
    entity_id: int
    ref: SceneRef
    kind: Literal["window", "door"]
    object_id: int
    label: LabelDetail
    facts: AdoptedFacts
    relations: list[RelationInScene]


class SceneFacts(BaseModel):
    """スキャンについて分かっている、採用中の値を 1 つにまとめた文書。"""

    scan: ScanDetail
    levels: list[LevelInScene]
    openings: list[OpeningInScene]
