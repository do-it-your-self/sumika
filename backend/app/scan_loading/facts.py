"""値のファイルの値を、事実の種類の制約に合うかを確かめて入れる。"""

from datetime import datetime

from sqlalchemy.orm import Session

from app.facts.adoption import add_fact, adopt_fact
from app.facts.models import Entity, Fact
from app.facts.validation import check_fact
from app.scan_loading.artifacts import PartFact, ScenePart
from app.scan_loading.entities import SceneEntities

CREATED_BY = "app.scan_loading"

# 3DGS から測った長さは、誤差が大きく当てにならないので入れない。
# 種類は残してあり、資料などの正確な長さは、API で入れられる
SKIPPED_LENGTHS = {
    "level.height_m",
    "opening.width_m",
    "opening.height_m",
    "opening.sill_height_m",
    "opening.head_height_m",
    "opening.height_above_outside_ground_m",
    "relation.distance_m",
    "relation.horizontal_distance_m",
    "relation.vertical_offset_m",
}


def load_facts(
    session: Session, entities: SceneEntities, parts: list[ScenePart], created_at: datetime
) -> None:
    """状態（採用や候補）は、書いてあればそのまま入れ、無ければ採用の規則で決める。"""
    items = [item for part in parts for item in part.facts if item.key not in SKIPPED_LENGTHS]
    # 規則で決めるときに、ほかの値の状態も変わる。書いてある状態が変わらないように、あとから入れる
    for item in sorted(items, key=lambda item: item.status is not None):
        _add_part_fact(session, entities[item.subject], item, created_at)
    session.flush()


def _add_part_fact(session: Session, entity: Entity, item: PartFact, created_at: datetime) -> None:
    fact = Fact(
        subject_entity_id=entity.id,
        created_at=created_at,
        created_by=CREATED_BY,
        **item.model_dump(exclude={"subject"}),
    )
    check_fact(session, entity, fact)
    if item.status is None:
        add_fact(session, fact)
        return
    session.add(fact)
    if item.status == "adopted":
        # 採用中の値を 1 つに保つため、前に採用した値があれば候補に戻す
        session.flush()
        adopt_fact(session, fact)
