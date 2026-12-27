from typing import Any

import pytest
from sqlalchemy.orm import Session

from app.facts.models import Entity, Fact
from app.facts.validation import InvalidFact, check_fact
from tests.sample_scan import SampleScan

BOX = {"center": [0, 1, 0], "axes": [[1, 0, 0], [0, 1, 0], [0, 0, 1]], "size": [2, 1, 0.1]}


@pytest.mark.parametrize(
    ("entity_type", "key", "unit", "value"),
    [
        ("opening", "opening.width_m", "m", 1.5),
        ("opening", "opening.width_m", "m", 2),
        ("opening", "opening.confirmed", None, "unsure"),
        ("opening", "opening.normal", None, [0, 0, 1.0]),
        ("opening", "object.box", None, BOX),
        ("space", "space.name", None, "見本の部屋"),
        ("space", "space.footprint", None, [[0, 0], [2, 0], [2, 2.5]]),
        ("level", "level.ground_plane", None, {"normal": [0, 1, 0], "point": [0, 0, 0]}),
    ],
)
def test_value_that_fits_its_kind_is_accepted(
    session: Session, entity_type: str, key: str, unit: str | None, value: Any
):
    check_fact(session, Entity(type=entity_type), Fact(key=key, unit=unit, value=value))


@pytest.mark.parametrize(
    ("entity_type", "key", "unit", "value", "message"),
    [
        ("opening", "opening.color", None, "赤", "種類はありません"),
        ("level", "opening.width_m", "m", 1.5, "level には付けられません"),
        ("opening", "opening.width_m", None, 1.5, 'unit は "m"'),
        ("opening", "opening.width_m", "cm", 150, 'unit は "m"'),
        ("opening", "opening.confirmed", "m", "unsure", "unit は null"),
        ("opening", "opening.width_m", "m", "1.5", "number の形"),
        ("opening", "opening.width_m", "m", True, "number の形"),
        ("opening", "opening.width_m", "m", None, "number の形"),
        ("opening", "opening.width_m", "m", float("nan"), "number の形"),
        ("opening", "opening.confirmed", None, "maybe", "opening、not_opening、unsure"),
        ("opening", "opening.normal", None, [0, 1], "vec3 の形"),
        ("opening", "opening.connects", None, [1.5], "ids の形"),
        ("opening", "object.box", None, {**BOX, "color": "赤"}, "oriented_box の形"),
        ("space", "space.name", None, 1, "text の形"),
        ("space", "space.footprint", None, [[0, 0], [2, 0]], "polygon_xz の形"),
        ("level", "level.ground_plane", None, {"normal": [0, 1, 0]}, "plane の形"),
    ],
)
def test_value_that_breaks_the_rules_of_its_kind_is_rejected(
    session: Session, entity_type: str, key: str, unit: str | None, value: Any, message: str
):
    with pytest.raises(InvalidFact, match=message):
        check_fact(session, Entity(type=entity_type), Fact(key=key, unit=unit, value=value))


def test_ids_must_point_to_entities_of_the_same_scan(session: Session, sample: SampleScan):
    opening = session.get_one(Entity, sample.window_opening.entity_id)
    other_scan = Entity(type="opening", scan_id=None)
    fact = Fact(key="opening.connects", value=[sample.tree.entity_id])

    check_fact(session, opening, fact)
    with pytest.raises(InvalidFact, match="このスキャンにありません"):
        check_fact(session, other_scan, fact)
