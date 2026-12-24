"""スキャンで測った値を、1 件ずつ、それだけ読んでも分かる短い文にする。

AI は、渡した文を単位にして根拠を示す。
どの値を使ったかが分かるように、1 つの文には値を 1 つだけ入れる。
"""

from collections import Counter
from collections.abc import Iterator, Sequence
from dataclasses import dataclass

from sqlalchemy.orm import Session

from app.chat.schemas import FactBasis, HouseObject
from app.facts.schemas import AdoptedFacts, FactValue
from app.scans.models import Scan
from app.scene.scene_facts import describe_scene
from app.scene.schemas import LevelInScene, OpeningInScene, RelationTarget

LEVEL_KINDS = {"outdoor_ground": "外の地面", "indoor_floor": "室内の床", "stairs": "階段"}
OPENING_KINDS = {"window": "窓", "door": "ドア"}

# 答えに使う値と、その呼び名。座標で表した位置や向きは、質問する人には意味が無いので使わない
OPENING_SIZES = {
    "opening.width_m": "{}の幅",
    "opening.height_m": "{}の高さ",
    "opening.sill_height_m": "床から{}の下端まで",
    "opening.head_height_m": "床から{}の上端まで",
    "opening.height_above_outside_ground_m": "外の地面から{}の下端まで",
}

# 値をそのまま言い切れないときの断り
OPENING_CAUTIONS = {
    ("opening.confirmed", "unsure"): "本物の窓やドアかは、はっきりしない",
    ("opening.measured_whole", "part"): "見えている一部だけの値で、全体の値ではない",
    ("opening.measured_whole", "unsure"): "全体の値かは、はっきりしない",
}
SOURCE_CAUTIONS = {
    "human_input": "人が入力した値",
    "ai_estimate": "AI が推定した値",
}


@dataclass(frozen=True)
class Measurement:
    text: str
    basis: FactBasis


def describe_measurements(session: Session, scan: Scan) -> list[Measurement]:
    scene = describe_scene(session, scan)
    level_names = _name_levels(scene.levels)
    opening_names = _name_openings(scene.openings)

    measurements = list(_describe_levels(scene.levels, level_names))
    for opening in scene.openings:
        if opening.object_id in opening_names:
            name = opening_names[opening.object_id]
            shown = HouseObject(object_id=opening.object_id, name=name)
            measurements += _describe_sizes(opening, shown)
            measurements += _describe_surroundings(opening, shown, level_names, opening_names)
    return measurements


def _name_levels(levels: list[LevelInScene]) -> dict[int, str]:
    """地面や床の呼び名を、対象の ID で引けるようにして返す。

    名前の値が無いものは、同じ種類の中で、下から数えた順で呼ぶ。
    """
    measured = [level for level in levels if "level.height_m" in level.facts]
    measured.sort(key=lambda level: level.facts["level.height_m"].value)
    names: dict[int, str] = {}
    counts: Counter[str] = Counter()
    for level in measured:
        kind = _level_kind(level)
        counts[kind] += 1
        names[level.entity_id] = f"下から {counts[kind]} 番目の{kind}"
        if "level.name" in level.facts:
            names[level.entity_id] = level.facts["level.name"].value
    return names


def _name_openings(openings: list[OpeningInScene]) -> dict[int, str]:
    """窓とドアの、番号の付いた呼び名を、物の ID で引けるようにして返す。"""
    names: dict[int, str] = {}
    counts: Counter[str] = Counter()
    for opening in openings:
        if _value_of(opening.facts, "opening.confirmed") != "not_opening":
            counts[opening.kind] += 1
            names[opening.object_id] = f"{OPENING_KINDS[opening.kind]} {counts[opening.kind]}"
    return names


def _describe_levels(levels: list[LevelInScene], names: dict[int, str]) -> Iterator[Measurement]:
    for level in levels:
        if level.entity_id in names:
            height = level.facts["level.height_m"]
            yield _measurement(
                f"{names[level.entity_id]}の高さは {height.value:.2f} m",
                f"{_level_kind(level)}の高さ",
                height,
                ["スキャンの基準の位置から測った高さなので、床や地面どうしの差だけに意味がある"],
            )


def _describe_sizes(opening: OpeningInScene, shown: HouseObject) -> Iterator[Measurement]:
    kind = OPENING_KINDS[opening.kind]
    cautions = [
        caution
        for (key, value), caution in OPENING_CAUTIONS.items()
        if _value_of(opening.facts, key) == value
    ]
    for key, size_name in OPENING_SIZES.items():
        if key in opening.facts:
            size = opening.facts[key]
            text = f"{size_name.format(f'{shown.name} ')}は約 {size.value:.2f} m"
            yield _measurement(text, size_name.format(kind), size, cautions, [shown])


def _describe_surroundings(
    opening: OpeningInScene,
    shown: HouseObject,
    level_names: dict[int, str],
    opening_names: dict[int, str],
) -> Iterator[Measurement]:
    kind = OPENING_KINDS[opening.kind]
    name = f"{shown.name} "
    for relation in opening.relations:
        target = _target_name(relation.target, level_names, opening_names)
        gap = relation.facts.get("relation.distance_m")
        height = relation.facts.get("relation.vertical_offset_m")
        if target is None:
            continue
        objects = [shown]
        if relation.target.object_id is not None:
            objects.append(HouseObject(object_id=relation.target.object_id, name=target))
        if relation.kind == "on_level" and height is not None:
            yield _measurement(
                f"{name}がある床は、{target}", f"{kind}の場所", height, objects=objects
            )
        if relation.kind == "near" and gap is not None:
            text = f"{name}の近くに{target}がある。すき間は約 {gap.value:.2f} m"
            yield _measurement(text, f"{kind}の近くにある物", gap, objects=objects)
        if relation.kind == "below" and height is not None:
            text = f"{name}の下に{target}がある。上端から{kind}の下端まで約 {height.value:.2f} m"
            yield _measurement(text, f"{kind}の下にある物", height, objects=objects)


def _measurement(
    text: str,
    name: str,
    fact: FactValue,
    cautions: Sequence[str] = (),
    objects: Sequence[HouseObject] = (),
) -> Measurement:
    remarks = []
    if fact.uncertainty is not None and "plus_minus" in fact.uncertainty:
        remarks.append(f"誤差は ±{fact.uncertainty['plus_minus']:.2f} m くらい")
    if fact.source in SOURCE_CAUTIONS:
        remarks.append(SOURCE_CAUTIONS[fact.source])
    remarks += cautions
    if remarks:
        text += f"（{'。'.join(remarks)}）"
    basis = FactBasis(fact_id=fact.id, name=name, source=fact.source, objects=tuple(objects))
    return Measurement(text, basis)


def _target_name(
    target: RelationTarget, level_names: dict[int, str], opening_names: dict[int, str]
) -> str | None:
    if target.object_id in opening_names:
        return opening_names[target.object_id]
    if target.label is not None:
        return target.label.ja
    return level_names.get(target.entity_id)


def _level_kind(level: LevelInScene) -> str:
    return LEVEL_KINDS.get(_value_of(level.facts, "level.kind"), "床")


def _value_of(facts: AdoptedFacts, key: str) -> object:
    if key not in facts:
        return None
    return facts[key].value
