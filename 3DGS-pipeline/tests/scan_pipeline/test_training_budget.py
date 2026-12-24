import pytest

from scan_pipeline.decision_points.training_budget import (
    TRAINING_BUDGET_1,
    TRAINING_BUDGET_2,
    TrainingBudget,
    TrainingPhotos,
)


def make_photos(photos: int) -> TrainingPhotos:
    return TrainingPhotos(photos=photos, uses_per_photo=32, max_splats=2_000_000)


@pytest.mark.parametrize(
    ("photos", "steps"), [(1_030, 33_000), (1_050, 34_000), (10, 5_000), (20_000, 400_000)]
)
def test_every_photo_is_used_as_often_however_many_there_are(photos: int, steps: int) -> None:
    answer = TRAINING_BUDGET_1.rule(make_photos(photos))
    assert (answer.steps, answer.growth_steps) == (steps, steps // 2)
    assert answer.max_splats == 2_000_000
    assert TRAINING_BUDGET_1.find_fault(make_photos(photos), answer) is None
    assert f"写真 {photos} 枚を 32.0 回ずつ" in answer.reason


@pytest.mark.parametrize(
    ("changes", "message"),
    [
        ({}, None),
        ({"steps": 4_999, "growth_steps": 1}, "steps は 5000 から 400000 まで"),
        ({"steps": 400_001}, "steps は 5000 から 400000 まで"),
        ({"growth_steps": 5_000}, None),
        ({"growth_steps": 5_001}, "growth_steps が steps を超えています"),
        ({"max_splats": 299_999}, "max_splats は 300000 から 10000000 まで"),
        ({"max_splats": 10_000_001}, "max_splats は 300000 から 10000000 まで"),
    ],
)
def test_an_answer_that_cannot_be_trained_is_refused(
    changes: dict[str, int], message: str | None
) -> None:
    values = {"steps": 5_000, "growth_steps": 2_500, "max_splats": 300_000, "reason": ""}
    fault = TRAINING_BUDGET_1.find_fault(
        make_photos(1_000), TrainingBudget(**{**values, **changes})
    )
    if message is None:
        assert fault is None
    else:
        assert fault.startswith(message)


def test_the_question_shows_the_photos_and_the_limits() -> None:
    text = TRAINING_BUDGET_1.question(make_photos(1_234)).text
    for value in ("1234", "32.0", "2000000", "5000", "400000", "300000", "10000000"):
        assert value in text


def test_each_round_has_a_decision_of_its_own() -> None:
    assert TRAINING_BUDGET_1.name == "training_budget_1"
    assert TRAINING_BUDGET_2.name == "training_budget_2"
