import pytest

from scan_pipeline.decision_points.alignment_acceptance import ALIGNMENT_ACCEPTANCE
from scan_processing.cameras.alignment import AlignmentCheck, Spread


def make_check(**changes) -> AlignmentCheck:
    """どの値も、受け入れる基準ちょうどの確認の結果。"""
    values = {
        "photos": 1234,
        "photos_placed": 1201,
        "landmarks_tried": 47,
        "landmarks": 40,
        "close": 34,
        "close_m": 0.1,
        "position_m_of_close": Spread(median=0.011, p90=0.022, max=0.033),
        "rotation_deg_of_close": Spread(median=0.44, p90=0.55, max=0.66),
        "position_m": Spread(median=0.077, p90=0.25, max=8.8),
        "rotation_deg": Spread(median=0.99, p90=5, max=101),
        "worst": [],
    }
    return AlignmentCheck(**{**values, **changes})


def test_accepts_when_most_of_the_landmarks_are_where_they_should_be() -> None:
    answer = ALIGNMENT_ACCEPTANCE.rule(make_check())
    assert answer.accept
    assert "目印 47 枚のうち 40 枚の位置が求まり、その 85% が 0.1 m 以内" in answer.reason
    assert "90 % が 0.25 m・5.0 度以内" in answer.reason


@pytest.mark.parametrize(
    "changes",
    [
        {"landmarks": 29, "close": 29},
        {"close": 33},
        {"position_m": Spread(median=0.077, p90=0.26, max=8.8)},
        {"rotation_deg": Spread(median=0.99, p90=5.1, max=101)},
    ],
)
def test_does_not_accept_when_one_of_the_values_is_worse(changes: dict) -> None:
    assert not ALIGNMENT_ACCEPTANCE.rule(make_check(**changes)).accept


def test_the_smallest_number_of_landmarks_is_accepted() -> None:
    assert ALIGNMENT_ACCEPTANCE.rule(make_check(landmarks=30, close=30)).accept


def test_the_question_shows_the_misfit_of_all_the_landmarks() -> None:
    text = ALIGNMENT_ACCEPTANCE.question(make_check()).text
    for value in ("1234", "1201", "47", "40", "34", "0.022", "0.55", "0.25", "8.8", "101"):
        assert value in text
