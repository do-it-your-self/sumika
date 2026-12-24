import json
import re
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

import anthropic
import numpy as np
import pytest
from PIL import Image

from scan_pipeline.errors import NeedsPerson
from scan_pipeline.records import RunStatus, decisions, stage_runs
from scan_pipeline.stages import opening_refinement
from scan_processing.labels.box_segmentation import Pointing
from scan_processing.scene.photo_measure import Extent
from scan_processing.scene.remeasure import Outline, Remeasured
from scan_processing.scene.scene_part import Fact, Source
from tests.scan_pipeline.fake_claude import FakeClaude
from tests.scan_pipeline.walked_house import WalkedHouse

SETTINGS = """
[claude]
model = "some-model"
input_usd_per_million = 4
output_usd_per_million = 20
[judges]
opening_validity = "claude"
mask_review = "{judge}"
"""
[STAGE] = opening_refinement.STAGES
# 写真は横 100、縦 80 で、窓の粒の枠は (40, 30, 59, 49)。まわりに 20 画素ずつ残して切り取る
CUT_SIZE = (60, 60)
FIRST_BOX = (20, 20, 39, 39)


class Judging(FakeClaude):
    """本物の窓の一部しか測れていないと答え、切り抜きには、決めておいた順に答える。"""

    def __init__(self) -> None:
        super().__init__()
        self.answers: list[dict[str, Any]] = []
        self.coverage = "part"
        self.asked: list[dict[str, Any]] = []

    def _respond(self, request):
        text = json.loads(request.content)["messages"][0]["content"][-1]["text"]
        answer = {"verdict": "opening", "coverage": self.coverage}
        if "- whole:" in text:
            self.asked.append(json.loads(re.search(r"\{\n.*?\n\}", text, re.DOTALL).group()))
            answer = self.answers.pop(0)
        self.text = json.dumps({"reason": "見た", **answer})
        return super()._respond(request)


class RefinedHouse(WalkedHouse):
    """切り抜きと計測は、渡されたものを覚えて、決めておいた結果を返す。"""

    def __init__(self, work_dir: Path):
        super().__init__(work_dir)
        self.pointed: list[list[Pointing]] = []
        self.finds_nothing = False
        self.measured: list[tuple[str, list[Outline], float | None]] = []
        self.found: Remeasured | None = Remeasured(
            Extent(1.4, 1.25, 2.45), 0.03, (0, 1), is_cut_off=False, is_usual=True
        )

    def segment(
        self, _python: str, _weights: Path, targets: Sequence[tuple[Path, Pointing]]
    ) -> list[np.ndarray]:
        self.pointed.append([pointing for _, pointing in targets])
        masks = []
        for path, pointing in targets:
            with Image.open(path) as picture:
                mask = np.zeros(picture.size[::-1], bool)
            left, top, right, bottom = pointing.box
            mask[top : bottom + 1, left : right + 1] = not self.finds_nothing
            masks.append(mask)
        return masks

    def remeasure(
        self, kind: str, outlines: list[Outline], _points, opening: np.ndarray, floor_m
    ) -> Remeasured | None:
        assert len(opening) == 400
        self.measured.append((kind, outlines, floor_m))
        if self.found is None:
            return None
        return replace(self.found, photos=tuple(n for n in self.found.photos if n < len(outlines)))

    def message(self) -> str:
        runs = stage_runs(self.version).read()
        [message] = [
            run.message for run in runs if run.stage == STAGE.name and run.status is RunStatus.DONE
        ]
        return message

    def facts(self) -> dict[tuple[str, str], Fact]:
        return {(fact.subject, fact.key): fact for fact in self.read("refinements").facts}


@pytest.fixture
def claude(monkeypatch: pytest.MonkeyPatch) -> Judging:
    judging = Judging()
    monkeypatch.setattr(anthropic, "Anthropic", judging.create_client)
    return judging


@pytest.fixture
def house(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch, own_gpu_lock: None, claude: Judging
) -> RefinedHouse:
    house = RefinedHouse(work_dir)
    monkeypatch.setattr(opening_refinement, "segment_boxes", house.segment)
    monkeypatch.setattr(opening_refinement, "remeasure", house.remeasure)
    return house


WHOLE = {"whole": True, "box": None, "include": [], "exclude": []}


def ask_again(box: list[int], **points: Any) -> dict[str, Any]:
    return {**WHOLE, "whole": False, "box": box, **points}


def settings_for(judge: str = "claude", more: str = "") -> str:
    return SETTINGS.format(judge=judge) + more


def test_measures_a_partial_window_again(house: RefinedHouse, claude: Judging) -> None:
    """1 枚目は 1 回で、2 枚目は枠と点を直してから、全体が入る。"""
    again = ask_again([10, 15, 50, 45], include=[[30, 30]], exclude=[[5, 5], [6, 6]])
    # 窓の 2 枚、ドアの切れ端の 1 枚の順
    claude.answers = [WHOLE, again, WHOLE, WHOLE]
    house.run(settings_for())
    first = Pointing(FIRST_BOX)
    second = Pointing((10, 15, 50, 45), ((30, 30),), ((5, 5), (6, 6)))
    assert house.pointed == [[first, first, first], [second]]
    [(kind, outlines, floor_m), (scrap, _, _)] = house.measured
    assert (kind, scrap) == ("window", "door")
    assert floor_m == pytest.approx(0.5, abs=0.03)
    assert [outline.box for outline in outlines] == [None, None]
    assert sorted(outline.mask.sum() for outline in outlines) == [20 * 20, 41 * 31]
    assert house.message() == (
        "一部しか測れていない窓とドア 2 か所のうち、2 か所を写真から測り直しました"
    )


def test_the_judge_sees_the_mask_in_the_cut_photo(house: RefinedHouse, claude: Judging) -> None:
    claude.answers = [WHOLE] * 3
    house.run(settings_for())
    assert claude.asked[0] == {
        "kind": "window",
        "photo": "000010.jpg",
        "picture": "mask_photos/1-1-1.jpg",
        "width": CUT_SIZE[0],
        "height": CUT_SIZE[1],
        "box": [*FIRST_BOX],
        "include": [],
        "exclude": [],
        "found": True,
    }
    with Image.open(house.version / "mask_photos" / "1-1-1.jpg") as picture:
        assert picture.size == CUT_SIZE
        red, green, _ = picture.getpixel((30, 30))
        assert green > red + 30
    subjects = [each.subject for each in decisions(house.version).read()]
    assert "opening:1/000010.jpg/1" in subjects


def test_writes_the_new_values_beside_the_old_ones(house: RefinedHouse, claude: Judging) -> None:
    claude.answers = [WHOLE] * 3
    house.run(settings_for())
    facts = house.facts()
    window = {key: fact.value for (ref, key), fact in facts.items() if ref == "opening:1"}
    before = {
        fact.key: fact.value for fact in house.read("openings").facts if fact.subject == "opening:1"
    }
    floor = before["opening.bottom_y_m"] - before["opening.sill_height_m"]
    ground = before["opening.bottom_y_m"] - before["opening.height_above_outside_ground_m"]
    assert window == {
        "opening.width_m": 1.4,
        "opening.height_m": 1.2,
        "opening.bottom_y_m": 1.25,
        "opening.top_y_m": 2.45,
        "opening.sill_height_m": pytest.approx(1.25 - floor, abs=0.0011),
        "opening.head_height_m": pytest.approx(2.45 - floor, abs=0.0011),
        "opening.height_above_outside_ground_m": pytest.approx(1.25 - ground, abs=0.0011),
        "opening.measured_whole": "whole",
    }
    width = facts["opening:1", "opening.width_m"]
    assert (width.source, width.uncertainty, width.unit) == (Source.AI, {"plus_minus": 0.03}, "m")
    assert width.method["tool"] == "refine_openings"
    assert [each["name"] for each in width.evidence] == ["000010.jpg", "000020.jpg"]
    assert facts["opening:1", "opening.sill_height_m"].method["level"] == "level:2"
    # 切れ端のドアの近くには、外の地面が無い
    assert ("opening:2", "opening.height_above_outside_ground_m") not in facts


def test_a_window_cut_off_by_the_photo_is_at_least_this_big(
    house: RefinedHouse, claude: Judging
) -> None:
    claude.answers = [WHOLE] * 3
    house.found = Remeasured(Extent(1.4, 1.25, 2.45), 0.02, (0,), is_cut_off=True, is_usual=True)
    house.run(settings_for())
    facts = house.facts()
    assert facts["opening:1", "opening.measured_whole"].value == "part"
    width = facts["opening:1", "opening.width_m"]
    assert width.uncertainty == {"plus_minus": 0.02, "lower_bound": True}
    assert "実際はこれより大きい" in width.method["detail"]


def test_only_the_photos_used_for_the_size_are_the_evidence(
    house: RefinedHouse, claude: Judging
) -> None:
    claude.answers = [WHOLE] * 3
    house.found = Remeasured(Extent(1.4, 1.25, 2.45), 0.02, (1,), is_cut_off=False, is_usual=True)
    house.run(settings_for())
    window = house.facts()["opening:1", "opening.width_m"]
    assert [each["name"] for each in window.evidence] == ["000020.jpg"]


def test_an_empty_mask_is_pointed_out_to_the_judge(house: RefinedHouse, claude: Judging) -> None:
    house.finds_nothing = True
    claude.answers = [ask_again([10, 10, 40, 40])] * 3
    house.run(settings_for(more="[stages.refine_openings]\nretries = 0"))
    assert [asked["found"] for asked in claude.asked] == [False] * 3


def test_a_window_that_may_not_be_whole_is_measured_too(
    house: RefinedHouse, claude: Judging
) -> None:
    claude.coverage = "unsure"
    claude.answers = [WHOLE] * 3
    house.run(settings_for())
    assert "2 か所を写真から" in house.message()


def test_an_impossible_size_is_not_written(house: RefinedHouse, claude: Judging) -> None:
    claude.answers = [WHOLE] * 3
    house.found = Remeasured(Extent(9, 1.25, 2.45), 0.02, (0,), is_cut_off=False, is_usual=False)
    house.run(settings_for())
    assert {key: fact.value for (_, key), fact in house.facts().items()} == {
        "opening.measured_whole": "unsure"
    }
    assert "幅 9.00 m、高さ 1.20 m" in next(iter(house.facts().values())).method["detail"]
    assert "0 か所を写真から" in house.message()


def test_the_given_box_is_used_when_the_mask_never_gets_whole(
    house: RefinedHouse, claude: Judging
) -> None:
    claude.answers = [ask_again([10, 10, 40, 40 + number]) for number in range(6)]
    house.run(settings_for(more="[stages.refine_openings]\nretries = 1\nphotos = 1"))
    assert len(house.pointed) == 2
    boxes = [outline.box for _, outlines, _ in house.measured for outline in outlines]
    assert boxes == [(10, 10, 40, 42), (10, 10, 40, 43)]


def test_a_photo_without_a_usable_answer_is_left_out(house: RefinedHouse, claude: Judging) -> None:
    # 枠の無い答えは使えない。ドアの切れ端の写真は、それしか無い
    broken = {**WHOLE, "whole": False}
    claude.answers = [WHOLE, broken, broken]
    house.run(settings_for())
    [(kind, outlines, _)] = house.measured
    assert (kind, len(outlines)) == ("window", 1)
    assert {ref for ref, _ in house.facts()} == {"opening:1"}


def test_a_window_seen_only_from_the_side_keeps_its_old_size(
    house: RefinedHouse, claude: Judging
) -> None:
    claude.answers = [WHOLE] * 3
    house.found = None
    house.run(settings_for())
    assert house.facts() == {}


def test_the_rule_measures_nothing_and_does_not_wait_for_the_gpu(
    house: RefinedHouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delattr("scan_pipeline.workflow.runner.hold_gpu")
    house.run(settings_for("rule"))
    assert (house.pointed, house.facts()) == ([], {})
    assert "が 2 か所あります" in house.message()
    assert "mask_review の判断を claude か human に" in house.message()


def test_nothing_is_done_when_every_opening_is_whole(
    house: RefinedHouse, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delattr("scan_pipeline.workflow.runner.hold_gpu")
    # 規則では、窓は全体を測れていて、切れ端は窓やドアではない
    house.run('[judges]\nmask_review = "human"')
    assert house.pointed == []
    assert house.message() == "一部しか測れていない窓とドアはありません"


def test_a_person_can_judge_the_masks(house: RefinedHouse) -> None:
    text = settings_for("human", "[stages.refine_openings]\nphotos = 1\n")
    with pytest.raises(NeedsPerson) as error:
        house.run(text)
    asked = re.findall(r'\[(answers.*?)\] に material = "(\w+)"', str(error.value))
    assert [table for table, _ in asked] == [
        'answers.mask_review."opening:1/000010.jpg/1"',
        'answers.mask_review."opening:2/000020.jpg/1"',
    ]
    answers = "".join(
        f'[{table}]\nmaterial = "{mark}"\nreason = "見た"\nwhole = true\n' for table, mark in asked
    )
    house.run(text + answers)
    assert house.facts()["opening:1", "opening.width_m"].source == Source.PERSON
