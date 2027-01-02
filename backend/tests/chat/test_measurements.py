from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.chat.measurements import describe_measurements
from app.chat.schemas import FactBasis, HouseObject, RelationBasis
from app.facts.models import Fact
from app.scene.models import Level, Relation
from tests.sample_scan import SampleScan, save, save_entity, save_fact


def texts_of(session: Session, sample: SampleScan) -> list[str]:
    return [measurement.text for measurement in describe_measurements(session, sample.scan)]


def test_each_value_becomes_a_sentence_with_its_basis(session: Session, sample: SampleScan):
    width = save_fact(session, sample.door_opening.entity_id, "opening.width_m", 0.7, unit="m")

    measurements = describe_measurements(session, sample.scan)

    assert [measurement.text for measurement in measurements] == [
        "窓 1 の幅は約 2.00 m",
        "窓 1 の近くに木がある。すき間は約 4.00 m",
        "窓 1 がある床は、下から 1 番目の床",
        "ドア 1 の幅は約 0.70 m",
    ]
    window = HouseObject(object_id=sample.window.id, name="窓 1")
    door = HouseObject(object_id=sample.door.id, name="ドア 1")
    tree = HouseObject(object_id=sample.tree.id, name="木")
    assert measurements[3].basis == FactBasis(
        fact_id=width.id, name="ドアの幅", source="measured_3dgs", objects=(door,)
    )
    assert [measurement.basis.objects for measurement in measurements[:3]] == [
        (window,),
        (window, tree),
        (window,),
    ]


def test_uncertain_value_is_told_with_its_reason(session: Session, sample: SampleScan):
    door = sample.door_opening.entity_id
    save_fact(session, door, "opening.confirmed", "unsure")
    save_fact(
        session,
        door,
        "opening.width_m",
        0.7,
        unit="m",
        source="ai_estimate",
        uncertainty={"plus_minus": 0.05},
    )

    assert texts_of(session, sample)[-1] == (
        "ドア 1 の幅は約 0.70 m"
        "（誤差は ±0.05 m くらい。AI が推定した値。本物の窓やドアかは、はっきりしない）"
    )


def test_opening_judged_not_to_be_one_is_left_out(session: Session, sample: SampleScan):
    save_fact(session, sample.window_opening.entity_id, "opening.confirmed", "not_opening")

    assert not any("窓" in text for text in texts_of(session, sample))


def test_floor_is_called_by_its_name_or_by_its_order(session: Session, sample: SampleScan):
    save_fact(session, sample.level.entity_id, "level.kind", "indoor_floor")
    save_fact(session, sample.level.entity_id, "level.name", "1 階")
    upper = save_entity(session, sample.scan.id, "level")
    save(session, Level(scan_id=sample.scan.id, entity_id=upper.id))
    save_fact(session, upper.id, "level.kind", "indoor_floor")
    save_fact(session, upper.id, "level.height_m", 2.9, unit="m")
    entity = save_entity(session, sample.scan.id, "relation")
    relation = Relation(
        scan_id=sample.scan.id,
        entity_id=entity.id,
        kind="on_level",
        subject_entity_id=sample.door.entity_id,
        target_entity_id=upper.id,
    )
    save(session, relation)

    texts = texts_of(session, sample)

    assert "窓 1 がある床は、1 階" in texts
    assert texts[-1] == "ドア 1 がある床は、下から 2 番目の室内の床"


def test_opening_has_the_same_name_as_a_neighbor(session: Session, sample: SampleScan):
    near = save_entity(session, sample.scan.id, "relation")
    save(
        session,
        Relation(
            scan_id=sample.scan.id,
            entity_id=near.id,
            kind="near",
            subject_entity_id=sample.window_opening.entity_id,
            target_entity_id=sample.door.entity_id,
        ),
    )
    save_fact(session, near.id, "relation.distance_m", 0.5, unit="m")

    [neighbor] = [
        measurement
        for measurement in describe_measurements(session, sample.scan)
        if "近くにドア" in measurement.text
    ]

    assert neighbor.text == "窓 1 の近くにドア 1がある。すき間は約 0.50 m"
    assert neighbor.basis.objects[1] == HouseObject(object_id=sample.door.id, name="ドア 1")


def test_surroundings_are_told_without_lengths(session: Session, sample: SampleScan):
    below = save_entity(session, sample.scan.id, "relation")
    save(
        session,
        Relation(
            scan_id=sample.scan.id,
            entity_id=below.id,
            kind="below",
            subject_entity_id=sample.window_opening.entity_id,
            target_entity_id=sample.tree.entity_id,
        ),
    )
    lengths = ("opening.width_m", "relation.distance_m")
    session.execute(delete(Fact).where(Fact.key.in_(lengths)))

    measurements = describe_measurements(session, sample.scan)

    assert [measurement.text for measurement in measurements] == [
        "窓 1 の近くに木がある",
        "窓 1 の下に木がある",
        "窓 1 がある床は、下から 1 番目の床",
    ]
    window = HouseObject(object_id=sample.window.id, name="窓 1")
    tree = HouseObject(object_id=sample.tree.id, name="木")
    assert measurements[0].basis == RelationBasis(name="窓の近くにある物", objects=(window, tree))
