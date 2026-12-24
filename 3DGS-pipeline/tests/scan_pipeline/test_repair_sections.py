import pytest

from scan_pipeline.decision_points.repair_sections import (
    REPAIR_SECTIONS,
    MoveChoice,
    Placement,
    Placements,
    UnplacedSection,
    UnplacedSections,
)


def make_choice(fit_of: list[int], misses_m: list[float], close: int = 5) -> MoveChoice:
    return MoveChoice(
        fit_of=fit_of, landmarks=9, close=close, turn_deg=12.5, scale=1.31, misses_m=misses_m
    )


def make_section(*choices: MoveChoice, number: int = 4, photos: int = 80) -> UnplacedSection:
    return UnplacedSection(
        section=number, start_s=61.5, end_s=93.25, photos=photos, choices=choices
    )


def make_unplaced(*sections: UnplacedSection) -> UnplacedSections:
    return UnplacedSections(sections=sections, close_m=0.1, drop_below=100)


def judge(*choices: MoveChoice, photos: int = 80) -> tuple[str, list[int]]:
    answer = REPAIR_SECTIONS.rule(make_unplaced(make_section(*choices, photos=photos)))
    [placement] = answer.placements
    assert placement.section == 4
    return placement.action, placement.fit_of


def find_fault(*placements: Placement) -> str | None:
    unplaced = make_unplaced(
        make_section(make_choice([3], [0.2, 0.25]), make_choice([5], [0.02, 0.26]), number=4),
        make_section(number=7),
    )
    return REPAIR_SECTIONS.find_fault(unplaced, Placements(placements=placements, reason=""))


def test_moves_a_section_like_the_one_next_to_it_when_its_landmarks_fit() -> None:
    assert judge(make_choice([3], [0.4, 0.5]), make_choice([5], [0.1, 0.02])) == ("move", [5])


def test_leaves_a_section_where_it_is_when_its_landmarks_fit_there() -> None:
    assert judge(make_choice([], [0.04, 0.05]), make_choice([3], [2.6, 2.7])) == ("move", [])


def test_one_landmark_is_not_enough_to_follow_the_section_next_to_it() -> None:
    assert judge(make_choice([], [0.01]), make_choice([3], [0.01])) == ("drop", [])


def test_every_landmark_has_to_fit_the_move_of_the_section_next_to_it() -> None:
    assert judge(make_choice([3], [0.01, 0.02, 0.11])) == ("drop", [])


@pytest.mark.parametrize("misses_m", [[], [0.03], [0.09, 0.1, 3.3]])
def test_moves_a_section_with_the_ones_it_was_fitted_together(misses_m: list[float]) -> None:
    assert judge(make_choice([3, 4], misses_m)) == ("move", [3, 4])


def test_does_not_move_a_section_whose_landmarks_mostly_miss() -> None:
    assert judge(make_choice([3, 4], [0.09, 0.11, 0.12])) == ("drop", [])


def test_uses_the_move_that_most_landmarks_agree_on() -> None:
    choices = [make_choice([3, 4], [], close=5), make_choice([4, 5], [], close=7)]
    assert judge(*choices) == ("move", [4, 5])
    assert judge(*reversed(choices)) == ("move", [4, 5])


def test_drops_a_short_section_that_cannot_be_checked_and_keeps_a_long_one() -> None:
    assert judge(photos=99) == ("drop", [])
    assert judge(photos=100) == ("keep", [])


def test_tells_how_many_sections_are_moved_dropped_and_kept() -> None:
    movable = make_choice([3], [0.01, 0.02])
    sections = [
        *(make_section(movable, number=number) for number in (4, 5, 6)),
        *(make_section(number=number) for number in (8, 9)),
        make_section(number=11, photos=500),
    ]
    answer = REPAIR_SECTIONS.rule(make_unplaced(*sections))
    assert [placement.section for placement in answer.placements] == [4, 5, 6, 8, 9, 11]
    for part in ("6 個の区間のうち、3 個は", "2 個は 100 枚に満たない", "1 個は確かめられない"):
        assert part in answer.reason
    assert REPAIR_SECTIONS.find_fault(make_unplaced(*sections), answer) is None


KEEP_THE_OTHER = Placement(section=7, action="keep", fit_of=[])


@pytest.mark.parametrize(
    "placement",
    [
        Placement(section=4, action="move", fit_of=[3]),
        Placement(section=4, action="drop", fit_of=[]),
        Placement(section=4, action="keep", fit_of=[]),
    ],
)
def test_other_answers_than_the_one_of_the_rule_may_fit(placement: Placement) -> None:
    assert find_fault(placement, KEEP_THE_OTHER) is None


@pytest.mark.parametrize("fit_of", [[5], [6], []])
def test_finds_a_move_that_the_landmarks_do_not_support(fit_of: list[int]) -> None:
    placement = Placement(section=4, action="move", fit_of=fit_of)
    fault = f"区間 4 の目印は、fit_of が {fit_of} の動かし方では重なりません"
    assert find_fault(placement, KEEP_THE_OTHER) == fault


@pytest.mark.parametrize("numbers", [[4], [4, 7, 7], [4, 7, 8]])
def test_finds_an_answer_that_is_not_about_every_section_once(numbers: list[int]) -> None:
    placements = [Placement(section=number, action="drop", fit_of=[]) for number in numbers]
    assert "区間 [4, 7] の 1 つずつに" in find_fault(*placements)


def test_the_question_shows_the_material() -> None:
    section = make_section(make_choice([3, 5], [0.042], close=8), photos=77)
    text = REPAIR_SECTIONS.question(make_unplaced(section)).text
    for value in ("61.5", "93.25", "77", "12.5", "1.31", "0.042", "100"):
        assert value in text
