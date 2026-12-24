import pytest

from scan_pipeline.decision_points.round_choice import ROUND_CHOICE, RoundScores
from scan_processing.training.scoring import SplatScore


def make_score(matched_psnr_db: float) -> SplatScore:
    return SplatScore(
        photos=12, psnr_db=17.25, ssim=0.625, matched_psnr_db=matched_psnr_db, matched_ssim=0.75
    )


@pytest.mark.parametrize(
    ("first", "second", "use"),
    [(21.5, 21.6, "second"), (21.5, 21.41, "second"), (21.5, 21.39, "first")],
)
def test_the_second_round_is_used_unless_it_is_clearly_worse(
    first: float, second: float, use: str
) -> None:
    scores = RoundScores(first=make_score(first), second=make_score(second))
    answer = ROUND_CHOICE.rule(scores)
    assert answer.use == use
    assert f"1 回目が {first:.2f} dB、2 回目が {second:.2f} dB" in answer.reason


def test_the_question_shows_the_scores_of_both_rounds() -> None:
    scores = RoundScores(first=make_score(21.5), second=make_score(22.25))
    text = ROUND_CHOICE.question(scores).text
    for value in ("17.25", "0.625", "21.5", "22.25", "0.75"):
        assert value in text
