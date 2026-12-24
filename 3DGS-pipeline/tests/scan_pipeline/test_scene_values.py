import json
import re
from pathlib import Path
from typing import Any

import anthropic
import pytest
from PIL import Image

from scan_pipeline.errors import NeedsPerson
from scan_pipeline.records import RunStatus, decisions, stage_runs
from scan_pipeline.stages import scene_values
from scan_processing.scene.scene_part import Fact, ScenePart, Source
from tests.scan_pipeline.fake_claude import FakeClaude
from tests.scan_pipeline.walked_house import (
    LAMP_ID,
    PHOTOS,
    SCRAP_ID,
    STOOL_ID,
    WINDOW_ID,
    WalkedHouse,
)

CLAUDE = """
[claude]
model = "some-model"
input_usd_per_million = 4
output_usd_per_million = 20
"""


@pytest.fixture
def house(work_dir: Path) -> WalkedHouse:
    return WalkedHouse(work_dir)


@pytest.fixture
def measured(house: WalkedHouse) -> WalkedHouse:
    house.run()
    return house


def messages(house: WalkedHouse) -> dict[str, str]:
    runs = stage_runs(house.version).read()
    return {run.stage: run.message for run in runs if run.status is RunStatus.DONE}


def facts_of(part: ScenePart, subject: str) -> dict[str, Fact]:
    return {fact.key: fact for fact in part.facts if fact.subject == subject}


def values_of(part: ScenePart, subject: str) -> dict[str, Any]:
    return {key: fact.value for key, fact in facts_of(part, subject).items()}


def test_finds_the_ground_and_the_floor(measured: WalkedHouse) -> None:
    levels = measured.read("levels")
    found = r"床の段が 2 つ見つかりました（外の地面 -0\.[12]\d m、家の中の床 0\.[45]\d m）"
    assert re.fullmatch(found, messages(measured)["levels"])
    assert values_of(levels, "scan") == {"frame.meters_per_unit": 1.0, "frame.up": [0, 1, 0]}
    assert [entity.ref for entity in levels.entities] == ["scan", "level:1", "level:2"]
    ground, floor = facts_of(levels, "level:1"), facts_of(levels, "level:2")
    assert ground["level.height_m"].value == pytest.approx(-0.2, abs=0.03)
    assert ground["level.kind"].value == "outdoor_ground"
    assert ground["level.ground_plane"].value["normal"] == pytest.approx([0, 1, 0], abs=0.01)
    assert floor["level.height_m"].value == pytest.approx(0.5, abs=0.03)
    assert floor["level.kind"].value == "indoor_floor"
    assert "level.ground_plane" not in floor
    assert floor["level.height_m"].uncertainty == {"plus_minus": 0.01}
    assert floor["level.kind"].uncertainty == {"confidence": 1.0}


def test_a_level_with_no_floor_around_it_has_no_kind(
    house: WalkedHouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(scene_values, "OUTDOOR_NAMES", ())
    monkeypatch.setattr(scene_values, "INDOOR_NAMES", ())
    house.run()
    level = values_of(house.read("levels"), "level:1")
    assert {*level} == {"level.height_m"}
    assert "外か家の中か分からない段 -0." in messages(house)["levels"]


def test_puts_every_object_on_a_level(measured: WalkedHouse) -> None:
    levels = measured.read("levels")
    assert {relation.subject: relation.target for relation in levels.relations} == {
        f"object:{number}": "level:2" for number in (WINDOW_ID, SCRAP_ID, STOOL_ID, LAMP_ID)
    }
    offset = values_of(levels, f"rel:on_level:{WINDOW_ID}")["relation.vertical_offset_m"]
    assert offset == pytest.approx(0.82, abs=0.04)


def test_measures_the_window(measured: WalkedHouse) -> None:
    openings = measured.read("openings")
    assert [entity.model_dump() for entity in openings.entities] == [
        {"type": "opening", "ref": "opening:1", "object": "object:1", "kind": "window"},
        {"type": "opening", "ref": "opening:2", "object": "object:2", "kind": "door"},
    ]
    facts = facts_of(openings, "opening:1")
    values = {key: fact.value for key, fact in facts.items()}
    box, normal = values.pop("object.box"), values.pop("opening.normal")
    assert box["center"] == pytest.approx([2, 1.8, -1], abs=0.03)
    assert box["size"] == pytest.approx([1.15, 0.96, 0.04], abs=0.03)
    assert [abs(value) for value in normal] == pytest.approx([0, 0, 1], abs=0.02)
    assert values == {
        "opening.width_m": pytest.approx(1.15, abs=0.03),
        "opening.height_m": pytest.approx(0.96, abs=0.03),
        "opening.bottom_y_m": pytest.approx(1.32, abs=0.02),
        "opening.top_y_m": pytest.approx(2.28, abs=0.02),
        "opening.sill_height_m": pytest.approx(0.82, abs=0.04),
        "opening.head_height_m": pytest.approx(1.78, abs=0.04),
        "opening.height_above_outside_ground_m": pytest.approx(1.52, abs=0.03),
    }
    assert {fact.source for fact in facts.values()} == {Source.MEASURED}
    assert {fact.status for fact in facts.values()} == {None}
    assert facts["opening.sill_height_m"].method["level"] == "level:2"
    assert facts["opening.width_m"].unit == "m"
    # 寸法は両端が、端の高さは 1 つの端だけが動きうる
    height, bottom = [
        facts[key].uncertainty["plus_minus"] for key in ("opening.height_m", "opening.bottom_y_m")
    ]
    assert height == pytest.approx(2 * bottom, abs=0.0011)
    assert box["size"][1] + height >= 1
    # 外の地面からの高さは、地面のでこぼこの分だけ、あいまいになる
    [floor, ground] = [
        facts[key].uncertainty["plus_minus"]
        for key in ("opening.sill_height_m", "opening.height_above_outside_ground_m")
    ]
    assert ground - floor == pytest.approx(0.005, abs=0.002)


def test_a_scrap_is_measured_but_not_adopted(measured: WalkedHouse) -> None:
    facts = facts_of(measured.read("openings"), "opening:2")
    assert {fact.status for fact in facts.values()} == {"candidate"}
    assert "切れ端とみられる" in facts["opening.width_m"].method["detail"]
    # 外の地面は、3 m より離れている
    assert "opening.height_above_outside_ground_m" not in facts
    assert messages(measured)["openings"] == (
        "窓とドア 2 か所の寸法を測りました（1 か所は小さすぎるので、寸法を採用しません）"
    )


def test_relates_the_window_to_what_is_around_it(measured: WalkedHouse) -> None:
    openings = measured.read("openings")
    related = [
        (relation.ref, relation.subject, relation.target)
        for relation in openings.relations
        if relation.subject == "opening:1"
    ]
    assert related == [
        ("rel:near:1:4", "opening:1", "object:4"),
        ("rel:near:1:5", "opening:1", "object:5"),
        ("rel:below:1:4", "opening:1", "object:4"),
    ]
    assert values_of(openings, "rel:near:1:4") == {
        "relation.distance_m": pytest.approx(0.45, abs=0.05),
        "relation.horizontal_distance_m": pytest.approx(0.18, abs=0.03),
        "relation.vertical_offset_m": pytest.approx(0.43, abs=0.03),
    }
    assert {*values_of(openings, "rel:below:1:4")} == {
        "relation.horizontal_distance_m",
        "relation.vertical_offset_m",
    }


def test_only_the_nearest_objects_and_all_below_are_related(
    house: WalkedHouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(scene_values, "NEIGHBOURS", 0)
    house.run()
    related = [each.ref for each in house.read("openings").relations]
    assert "rel:below:1:4" in related
    assert not any(ref.startswith("rel:near:") for ref in related)


def test_an_opening_in_no_photo_is_judged_by_its_size(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setitem(PHOTOS, SCRAP_ID, ())
    house = WalkedHouse(work_dir)
    house.run()
    fact = facts_of(house.read("judgements"), "opening:2")["opening.confirmed"]
    assert (fact.value, fact.evidence) == ("not_opening", None)


def test_the_rule_judges_the_windows_by_their_size(measured: WalkedHouse) -> None:
    judged = measured.read("judgements")
    window, scrap = facts_of(judged, "opening:1"), facts_of(judged, "opening:2")
    assert (window["opening.confirmed"].value, window["opening.measured_whole"].value) == (
        "opening",
        "whole",
    )
    assert (scrap["opening.confirmed"].value, scrap["opening.measured_whole"].value) == (
        "not_opening",
        "part",
    )
    assert window["opening.confirmed"].source == Source.MEASURED
    assert window["opening.confirmed"].method["detail"].startswith("幅 1.1")
    assert window["opening.confirmed"].evidence == [{"type": "photo", "name": "000010.jpg"}]
    thumbnail = facts_of(judged, "object:1")["object.thumbnail_photo"]
    assert thumbnail.value == "000010.jpg"
    assert [photo["name"] for photo in thumbnail.evidence] == ["000010.jpg", "000020.jpg"]
    # 写真が 1 枚しか無ければ、選ぶまでもない
    assert facts_of(judged, "object:2") == {}
    assert messages(measured)["judge_scene"] == (
        "窓とドア 2 か所のうち、本物は 1 か所です（0 か所は、一部しか測れていません）"
    )


def test_the_judge_sees_the_measured_values_and_the_photos(measured: WalkedHouse) -> None:
    [record] = [
        each
        for each in decisions(measured.version).read()
        if (each.point, each.subject) == ("opening_validity", "opening:1")
    ]
    values = values_of(measured.read("openings"), "opening:1")
    assert record.context == {
        "kind": "window",
        "width_m": values["opening.width_m"],
        "height_m": values["opening.height_m"],
        "depth_m": values["object.box"]["size"][2],
        "sill_height_m": values["opening.sill_height_m"],
        "above_ground_m": values["opening.height_above_outside_ground_m"],
        "photo": "000010.jpg",
        "picture": "opening_photos/1-1.jpg",
    }
    with Image.open(measured.version / record.context["picture"]) as picture:
        assert picture.size == (44, 44)


def test_the_answer_of_claude_is_told_from_a_measured_one(
    house: WalkedHouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    claude = FakeClaude('{"verdict": "opening", "coverage": "part", "reason": "下半分だけ"}')
    monkeypatch.setattr(anthropic, "Anthropic", claude.create_client)
    house.run(f'{CLAUDE}[judges]\nopening_validity = "claude"')
    facts = facts_of(house.read("judgements"), "opening:1")
    assert facts["opening.measured_whole"].value == "part"
    assert facts["opening.measured_whole"].source == Source.AI
    assert facts["opening.measured_whole"].method["detail"] == "下半分だけ"
    kinds = [part["type"] for part in claude.requests[0]["messages"][0]["content"]]
    assert sorted(kinds) == ["image", "text"]
    assert "一部しか測れていません" in messages(house)["judge_scene"]


def test_a_person_is_told_every_missing_answer_at_once(house: WalkedHouse) -> None:
    judges = '[judges]\nopening_validity = "human"\n'
    with pytest.raises(NeedsPerson) as error:
        house.run(judges)
    asked = re.findall(r'\[(answers.*?)\] に material = "(\w+)"', str(error.value))
    assert [table for table, _ in asked] == [
        'answers.opening_validity."opening:1"',
        'answers.opening_validity."opening:2"',
    ]
    answers = "".join(
        f'[{table}]\nmaterial = "{mark}"\nreason = "見た"\n'
        'verdict = "opening"\ncoverage = "whole"\n'
        for table, mark in asked
    )
    house.run(judges + answers)
    fact = facts_of(house.read("judgements"), "opening:2")["opening.confirmed"]
    assert (fact.value, fact.source) == ("opening", Source.PERSON)


def test_the_files_have_only_what_sumika_can_read(measured: WalkedHouse) -> None:
    for name in ("levels", "openings", "judgements", "refinements"):
        path = measured.version / "out" / "scene" / f"{name}.json"
        part = json.loads(path.read_text(encoding="utf-8"))
        assert {*part} == {"format", "entities", "relations", "facts", "object_photos"}
        assert part["format"] == "scene-part/1"
        assert not any(value is None for fact in part["facts"] for value in fact.values())


def test_a_house_without_levels_is_told(house: WalkedHouse) -> None:
    house.walk_only(39)
    house.run()
    assert messages(house)["levels"] == "同じ高さを歩いた所が短く、床の段が見つかりませんでした"
    values = values_of(house.read("openings"), "opening:1")
    assert "opening.width_m" in values
    assert "opening.sill_height_m" not in values
