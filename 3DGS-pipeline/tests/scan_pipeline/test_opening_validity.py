from pathlib import Path
from typing import Any

import pytest

from scan_pipeline.decision_points.opening_validity import OPENING_VALIDITY, OpeningToJudge


def make_opening(kind: str, width_m: float, height_m: float, **others: Any) -> OpeningToJudge:
    values = {"depth_m": 0.05, "sill_height_m": 0.8, "above_ground_m": None}
    values |= {"photo": "7.jpg", "picture": "opening_photos/1-1.jpg", "folder": Path("v1")}
    return OpeningToJudge(kind=kind, width_m=width_m, height_m=height_m, **{**values, **others})


@pytest.mark.parametrize(
    ("kind", "size", "verdict", "coverage"),
    [
        ("window", (0.24, 1.0), "not_opening", "part"),
        ("window", (1.0, 0.24), "not_opening", "part"),
        ("window", (0.25, 1.0), "opening", "part"),
        ("window", (0.3, 0.3), "opening", "whole"),
        ("window", (3.0, 2.5), "opening", "whole"),
        ("window", (3.1, 1.0), "opening", "part"),
        ("window", (1.0, 2.6), "opening", "part"),
        ("door", (0.6, 1.7), "opening", "whole"),
        ("door", (2.0, 2.6), "opening", "whole"),
        ("door", (0.59, 2.0), "opening", "part"),
        ("door", (0.8, 1.69), "opening", "part"),
    ],
)
def test_the_rule_looks_at_the_size(
    kind: str, size: tuple[float, float], verdict: str, coverage: str
) -> None:
    answer = OPENING_VALIDITY.rule(make_opening(kind, *size))
    assert (answer.verdict, answer.coverage) == (verdict, coverage)
    assert f"幅 {size[0]:.2f} m、高さ {size[1]:.2f} m" in answer.reason


def test_the_question_shows_the_photo_and_the_values() -> None:
    question = OPENING_VALIDITY.question(make_opening("door", 0.875, 2.125))
    assert question.images == (Path("v1/opening_photos/1-1.jpg"),)
    assert "「ドア」の名前" in question.text
    assert "赤い枠" in question.text
    for value in ("0.875", "2.125", "0.05", "0.8"):
        assert value in question.text


def test_an_opening_in_no_photo_is_asked_without_one() -> None:
    question = OPENING_VALIDITY.question(make_opening("window", 1, 1, photo=None, picture=None))
    assert question.images == ()
    assert "赤い枠" not in question.text
