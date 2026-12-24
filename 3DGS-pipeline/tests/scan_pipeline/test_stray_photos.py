import pytest

from scan_pipeline.decision_points.stray_photos import (
    STRAY_PHOTOS,
    StrayRun,
    StrayRuns,
    StraysToLeaveOut,
)


def make_run(photos: int = 10, gap_before_s: float = 2.1, gap_after_s: float = 2.1) -> StrayRun:
    return StrayRun(
        photos=photos,
        start_s=61.5,
        end_s=93.25,
        away_m=4.4,
        gap_before_s=gap_before_s,
        step_before_m=5.5,
        gap_after_s=gap_after_s,
        step_after_m=6.6,
        from_reference_m=7.7,
    )


def make_runs(*runs: StrayRun) -> StrayRuns:
    return StrayRuns(runs=runs, isolated_s=2, max_photos=10)


@pytest.mark.parametrize(
    ("run", "left_out"),
    [
        (make_run(), True),
        (make_run(gap_before_s=2), False),
        (make_run(gap_after_s=2), False),
        (make_run(photos=11), False),
    ],
)
def test_leaves_out_a_few_photos_that_are_cut_off_from_the_others(
    run: StrayRun, left_out: bool
) -> None:
    assert STRAY_PHOTOS.rule(make_runs(run)).leave_out == [0] * left_out


def test_tells_which_ones_are_left_out() -> None:
    walked = make_run(gap_before_s=0.5)
    runs = make_runs(walked, make_run(), walked, make_run())
    answer = STRAY_PHOTOS.rule(runs)
    assert answer.leave_out == [1, 3]
    assert "4 か所のうち 2 か所" in answer.reason
    assert STRAY_PHOTOS.find_fault(runs, answer) is None


def test_finds_an_answer_about_photos_that_are_not_there() -> None:
    answer = StraysToLeaveOut(leave_out=[0, 2], reason="")
    fault = STRAY_PHOTOS.find_fault(make_runs(make_run(), make_run()), answer)
    assert "leave_out の 2 は" in fault


def test_the_question_shows_the_material() -> None:
    text = STRAY_PHOTOS.question(make_runs(make_run(photos=8, gap_before_s=3.3))).text
    values = (
        "61.5",
        "93.25",
        "8",
        "3.3",
        "2.1",
        "4.4",
        "5.5",
        "6.6",
        "7.7",
        "前後 20 秒",
        "2 m より",
    )
    for value in values:
        assert value in text
