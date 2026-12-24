from sqlalchemy.orm import Session

from app.chat.measurements import describe_measurements
from app.chat.schemas import FactBasis, HouseObject
from app.scene.models import Level, Relation
from tests.sample_scan import SampleScan, save, save_entity, save_fact


def texts_of(session: Session, sample: SampleScan) -> list[str]:
    return [measurement.text for measurement in describe_measurements(session, sample.scan)]


def test_each_value_becomes_a_sentence_with_its_basis(session: Session, sample: SampleScan):
    width = save_fact(session, sample.door_opening.entity_id, "opening.width_m", 0.7, unit="m")

    measurements = describe_measurements(session, sample.scan)

    assert [measurement.text for measurement in measurements] == [
        "下から 1 番目の床の高さは 0.00 m"
        "（スキャンの基準の位置から測った高さなので、床や地面どうしの差だけに意味がある）",
        "窓 1 の幅は約 2.00 m",
        "窓 1 の近くに木がある。すき間は約 4.00 m",
        "ドア 1 の幅は約 0.70 m",
    ]
    window = HouseObject(object_id=sample.window.id, name="窓 1")
    door = HouseObject(object_id=sample.door.id, name="ドア 1")
    tree = HouseObject(object_id=sample.tree.id, name="木")
    assert measurements[3].basis == FactBasis(
        fact_id=width.id, name="ドアの幅", source="measured_3dgs", objects=(door,)
    )
    assert [measurement.basis.objects for measurement in measurements[:3]] == [
        (),
        (window,),
        (window, tree),
    ]


def test_uncertain_value_is_told_with_its_reason(session: Session, sample: SampleScan):
    door = sample.door_opening.entity_id
    save_fact(session, door, "opening.measured_whole", "part")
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
        "（誤差は ±0.05 m くらい。AI が推定した値。見えている一部だけの値で、全体の値ではない）"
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
    save_fact(session, entity.id, "relation.vertical_offset_m", 0.0, unit="m")

    texts = texts_of(session, sample)

    assert texts[0].startswith("1 階の高さは 0.00 m")
    assert texts[1].startswith("下から 2 番目の室内の床の高さは 2.90 m")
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

    neighbor = describe_measurements(session, sample.scan)[-1]

    assert neighbor.text == "窓 1 の近くにドア 1がある。すき間は約 0.50 m"
    assert neighbor.basis.objects[1] == HouseObject(object_id=sample.door.id, name="ドア 1")
