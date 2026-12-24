import re
from pathlib import Path
from typing import Any

import anthropic
import pytest

from scan_pipeline.decision_points.mask_review import MASK_REVIEW, MaskToReview, MaskVerdict
from scan_pipeline.decisions.desk import find_fault, mark_material


def make_mask(**others: Any) -> MaskToReview:
    values = {"kind": "window", "photo": "7.jpg", "picture": "mask_photos/1-1-1.jpg"}
    values |= {"width": 600, "height": 400, "box": (100, 90, 300, 250), "found": True}
    values |= {"include": ((150, 120),), "exclude": (), "folder": Path("v1")}
    return MaskToReview(**{**values, **others})


@pytest.mark.parametrize(
    ("answer", "fault"),
    [
        ({"whole": True}, None),
        ({"whole": False, "box": (0, 0, 599, 399)}, None),
        ({"whole": False}, "box が要ります"),
        ({"whole": False, "box": (300, 90, 300, 250)}, "左、上、右、下の順"),
        ({"whole": False, "box": (100, 250, 300, 90)}, "左、上、右、下の順"),
        ({"whole": False, "box": (0, 0, 600, 399)}, r"\(600, 399\) が、横 600、縦 400"),
        ({"whole": False, "box": (0, 0, 9, 9), "include": ((-1, 0),)}, "画像の外"),
        ({"whole": False, "box": (0, 0, 9, 9), "exclude": ((0, 400),)}, "画像の外"),
    ],
)
def test_a_mask_that_is_not_whole_needs_a_box_in_the_picture(
    answer: dict[str, Any], fault: str | None
) -> None:
    found = find_fault(MASK_REVIEW, make_mask(), MaskVerdict(reason="見た", **answer))
    if fault is None:
        assert found is None
    else:
        assert re.search(fault, found)


def test_a_mask_with_nothing_in_it_is_not_whole() -> None:
    answer = MaskVerdict(whole=True, reason="見た")
    assert find_fault(MASK_REVIEW, make_mask(found=False), answer) is not None


def test_the_rule_does_not_say_that_the_mask_is_whole() -> None:
    answer = MASK_REVIEW.rule(make_mask())
    assert (answer.whole, answer.box) == (False, (100, 90, 300, 250))


def test_the_question_shows_the_mask_and_its_size() -> None:
    question = MASK_REVIEW.question(make_mask())
    assert question.images == (Path("v1/mask_photos/1-1-1.jpg"),)
    assert "赤い枠で指した窓" in question.text
    assert "横 600、縦 400" in question.text


def test_the_places_are_asked_as_whole_numbers() -> None:
    """位置ごとに型を決めた配列は、中身の型が Claude に伝わらない。"""
    kinds = anthropic.transform_schema(MaskVerdict)["$defs"]
    assert kinds["Box"]["items"] == kinds["Point"]["items"] == {"type": "integer"}


def test_an_answer_stays_usable_when_the_folder_moves() -> None:
    assert mark_material(make_mask()) == mark_material(make_mask(folder=Path("v2")))
    assert mark_material(make_mask()) != mark_material(make_mask(include=()))
