import json
from pathlib import Path

import numpy as np
import pytest

from scan_pipeline.decision_points.object_review import ObjectToReview
from scan_pipeline.errors import NeedsPerson, PipelineError
from scan_pipeline.records import RunStatus, stage_runs
from scan_pipeline.stages.objects_to_keep import list_objects
from scan_processing.labels.files import read_labels
from tests.scan_pipeline.labeled_house import (
    CHAIR,
    FAR_CHAIR,
    GROUND,
    LAND,
    NEAR_CHAIR,
    OUTSIDE_CHAIR,
    WINDOW,
    WINDOW_ID,
    LabeledHouse,
)


@pytest.fixture
def house(work_dir: Path) -> LabeledHouse:
    return LabeledHouse(work_dir)


@pytest.fixture
def reviewed(house: LabeledHouse) -> LabeledHouse:
    """敷地の範囲を決めて、名前の合っている物を選ぶ所まで流したスキャン。"""
    house.answer_land(LAND)
    with pytest.raises(NeedsPerson, match="object_review"):
        house.run()
    return house


def results(house: LabeledHouse) -> dict[str, str]:
    runs = stage_runs(house.version).read()
    return {run.stage: run.message for run in runs if run.status is RunStatus.DONE}


def test_tells_how_to_answer(house: LabeledHouse) -> None:
    with pytest.raises(NeedsPerson, match="answer に land_range を付けて流すと"):
        house.run()


def test_hands_over_only_what_was_chosen(reviewed: LabeledHouse) -> None:
    assert results(reviewed) == {
        # 2.6 m と 3 m の長方形
        "land": "敷地（約 8 m²）の外にある物 1 個を外しました",
        "link_photos": "3 個の物の写真を選びました",
    }
    reviewed.answer_objects([WINDOW_ID, FAR_CHAIR])
    reviewed.run()
    assert results(reviewed)["object_review"] == "3 個の物のうち、2 個を残しました"

    made = read_labels(reviewed.version / "out" / "splat")
    parts = np.split(made.objects, np.cumsum([120, 140, 130, 110]))
    kept = [WINDOW_ID, 0, FAR_CHAIR, 0, 0]
    assert [np.unique(part).tolist() for part in parts] == [[number] for number in kept]
    names = [np.unique(part).tolist() for part in np.split(made.labels, [120, 260, 390, 500])]
    # 地面は敷地の外にもはみ出しているので、内だけに名前が残る
    assert names == [[WINDOW], [0], [CHAIR], [0], [0, GROUND]]
    assert [each.id for each in made.table.objects] == [WINDOW_ID, FAR_CHAIR]
    assert made.table.splat.file == "splat.sog"
    assert (reviewed.version / "out" / "splat" / "splat.sog").read_bytes() == b"abc"

    path = reviewed.version / "out" / "scene" / "object-photos.json"
    part = json.loads(path.read_text(encoding="utf-8"))
    assert {*part} == {"format", "object_photos"}
    assert part["format"] == "scene-part/1"
    [window, chair] = part["object_photos"]
    assert (window["object"], chair["object"]) == (WINDOW_ID, FAR_CHAIR)
    assert [photo["rank"] for photo in window["photos"]] == [1, 2, 3]
    first = window["photos"][0]
    assert {*first} == {
        "photo",
        "rank",
        "visible_splats",
        "agreeing_splats",
        "box_px",
        "in_frame",
    }
    assert (first["visible_splats"], first["agreeing_splats"]) == (120, 120)
    # 椅子は写真の左半分に写り、そこの切り抜きは窓なので、名前が合わない
    assert {photo["agreeing_splats"] for photo in chair["photos"]} == {0}


def test_the_range_may_be_left_open(house: LabeledHouse) -> None:
    house.answer_land([])
    with pytest.raises(NeedsPerson, match="object_review"):
        house.run()
    assert results(house)["land"] == "範囲を決めていないので、何も外しませんでした"
    table = read_labels(house.version / "labels" / "in_land").table
    every = [WINDOW_ID, NEAR_CHAIR, FAR_CHAIR, OUTSIDE_CHAIR]
    assert [each.id for each in table.objects] == every


def test_the_number_of_photos_can_be_chosen(house: LabeledHouse) -> None:
    house.answer_land(LAND)
    with pytest.raises(NeedsPerson):
        house.run("[stages.link_photos]\ncount = 2")
    photos = json.loads((house.version / "object_photos.json").read_text(encoding="utf-8"))
    assert {number: len(each) for number, each in photos.items()} == {"1": 2, "2": 2, "3": 2}


def test_how_deep_a_photo_sees_can_be_chosen(house: LabeledHouse) -> None:
    house.answer_land(LAND)
    with pytest.raises(NeedsPerson):
        # 粒は、奥行き 1 cm の中に散らばっている
        house.run("[stages.link_photos]\ndepth_m = 0.001")
    photos = json.loads((house.version / "object_photos.json").read_text(encoding="utf-8"))
    assert photos["1"][0]["visible_splats"] < 60


def test_an_object_cut_by_the_range_must_be_as_large_as_the_others(house: LabeledHouse) -> None:
    # 近い椅子（140 粒）の、半分だけが内に入る。物に分けたときは、100 粒からを物とみなした
    house.answer_land([[-2, -3], [0.45, -3], [0.45, 0], [-2, 0]])
    with pytest.raises(NeedsPerson, match="object_review"):
        house.run()
    table = read_labels(house.version / "labels" / "in_land").table
    assert list_objects(table).objects == [
        ObjectToReview(id=WINDOW_ID, label="window", splats=120),
        ObjectToReview(id=FAR_CHAIR, label="chair", splats=130),
    ]


def test_an_object_in_no_photo_is_counted(house: LabeledHouse) -> None:
    house.answer_land([])
    for mask in (house.version / "sam3" / "abc").iterdir():
        mask.unlink()
    with pytest.raises(NeedsPerson):
        house.run()
    message = "4 個の物の写真を選びました（4 個は、どの写真にも写っていません）"
    assert results(house)["link_photos"] == message


def test_the_range_is_asked_again_only_when_the_coordinates_change(
    reviewed: LabeledHouse,
) -> None:
    # 粒が変わっても、範囲は家の座標で決めてあるので、同じ答えを使う
    with pytest.raises(NeedsPerson, match="object_review"):
        reviewed.run(rerun_from="land")
    reviewed.positions.write_bytes(b"positionz")
    with pytest.raises(NeedsPerson, match="「敷地の範囲」.*今ある答えは、今の材料を見て"):
        reviewed.run(rerun_from="land")


def test_the_objects_are_asked_again_when_they_change(reviewed: LabeledHouse) -> None:
    reviewed.answer_objects([WINDOW_ID])
    reviewed.run()
    reviewed.answer_land([])
    with pytest.raises(NeedsPerson, match="「名前が合っている物」.*今ある答えは、今の材料を見て"):
        reviewed.run(rerun_from="land")


def test_an_object_that_is_not_there_cannot_be_kept(reviewed: LabeledHouse) -> None:
    reviewed.answer_objects([OUTSIDE_CHAIR, WINDOW_ID])
    with pytest.raises(PipelineError, match=f"keep の {OUTSIDE_CHAIR} は、物の番号にありません"):
        reviewed.run()


@pytest.mark.parametrize("corners", [LAND[:1], LAND[:2]])
def test_a_range_needs_three_corners(house: LabeledHouse, corners: list[list[float]]) -> None:
    house.answer_land(corners)
    with pytest.raises(PipelineError, match="3 つ以上"):
        house.run()
