"""スキャンで測った値から、窓とドアの重さと、その根拠を出す。"""

from collections.abc import Iterable
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts.schemas import AdoptedFacts
from app.scans.models import Scan
from app.scene.models import Relation
from app.scene.opening_names import name_openings
from app.scene.scene_facts import describe_scene
from app.scene.schemas import OpeningInScene, RelationInScene, SceneFacts
from app.security_notes.schemas import Severity, UnmeasuredOpening
from app.security_notes.severity import Foothold, height_to_climb, severity_of

ABOVE_GROUND = "opening.height_above_outside_ground_m"

# 人が乗れる物の、ラベルの名前。鉢植えや袋のように、乗ると崩れる物は入れない
STANDABLE = {
    "ac_outdoor_unit",
    "bench",
    "bicycle",
    "car",
    "chair",
    "fence",
    "gate",
    "handrail",
    "motorcycle",
    "shed",
    "stairs",
}


@dataclass(frozen=True)
class AssessedOpening:
    opening_id: int
    object_id: int
    name: str
    height_m: float
    severity: Severity
    evidence: list[str]


@dataclass(frozen=True)
class Assessment:
    openings: list[AssessedOpening]
    unmeasured: list[UnmeasuredOpening]


def assess_openings(session: Session, scan: Scan) -> Assessment:
    """窓とドアを、届きやすい順に並べて返す。"""
    scene = describe_scene(session, scan)
    names = name_openings(scene.openings)
    outdoor_entity_ids = _find_outdoor_entities(session, scene)
    openings = []
    unmeasured = []
    for opening in scene.openings:
        if opening.object_id not in names:
            continue
        name = names[opening.object_id]
        if ABOVE_GROUND not in opening.facts:
            unmeasured.append(UnmeasuredOpening(object_id=opening.object_id, name=name))
            continue
        openings.append(_assess(opening, name, outdoor_entity_ids))
    openings.sort(key=lambda opening: opening.height_m)
    return Assessment(openings, unmeasured)


def _assess(opening: OpeningInScene, name: str, outdoor_entity_ids: set[int]) -> AssessedOpening:
    above_ground_m = opening.facts[ABOVE_GROUND].value
    footholds = list(_find_footholds(opening.relations, above_ground_m, outdoor_entity_ids))
    height_m = height_to_climb(above_ground_m, footholds)
    return AssessedOpening(
        opening_id=opening.id,
        object_id=opening.object_id,
        name=name,
        height_m=height_m,
        severity=severity_of(height_m),
        evidence=_describe_evidence(opening.facts, above_ground_m, footholds),
    )


def _find_footholds(
    relations: list[RelationInScene], above_ground_m: float, outdoor_entity_ids: set[int]
) -> Iterable[Foothold]:
    for relation in relations:
        target = relation.target
        gap = relation.facts.get("relation.vertical_offset_m")
        if relation.kind != "below" or target.label is None or gap is None:
            continue
        # 窓の下には、室内の物もある
        if target.entity_id not in outdoor_entity_ids or target.label.name not in STANDABLE:
            continue
        top_m = above_ground_m - gap.value
        if top_m > 0:
            yield Foothold(target.label.ja, top_m, gap.value)


def _find_outdoor_entities(session: Session, scene: SceneFacts) -> set[int]:
    """外の地面に載っている物の、対象の ID。"""
    ground_ids = [
        level.entity_id
        for level in scene.levels
        if "level.kind" in level.facts and level.facts["level.kind"].value == "outdoor_ground"
    ]
    return set(
        session.scalars(
            select(Relation.subject_entity_id).where(
                Relation.kind == "on_level", Relation.target_entity_id.in_(ground_ids)
            )
        )
    )


def _describe_evidence(
    facts: AdoptedFacts, above_ground_m: float, footholds: list[Foothold]
) -> list[str]:
    evidence = [f"外の地面から下端まで約 {above_ground_m:.2f} m"]
    for foothold in footholds:
        evidence.append(
            f"下に、足場になりうる{foothold.name}がある。"
            f"地面から上端まで約 {foothold.top_m:.2f} m、"
            f"上端から窓やドアの下端まで約 {foothold.gap_m:.2f} m"
        )
    if "opening.width_m" in facts and "opening.height_m" in facts:
        width, height = facts["opening.width_m"].value, facts["opening.height_m"].value
        evidence.append(f"幅約 {width:.2f} m、高さ約 {height:.2f} m")
    if "opening.confirmed" in facts and facts["opening.confirmed"].value == "unsure":
        evidence.append("本物の窓やドアかは、はっきりしない")
    if "opening.measured_whole" in facts and facts["opening.measured_whole"].value != "whole":
        evidence.append("一部だけを測った値かもしれないので、実際の下端は、もっと低いことがある")
    return evidence
