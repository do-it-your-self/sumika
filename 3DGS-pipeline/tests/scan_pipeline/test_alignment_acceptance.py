import pytest

from scan_pipeline.decision_points.alignment_acceptance import (
    ALIGNMENT_ACCEPTANCE,
    is_walk_in_place,
    list_places,
)
from scan_processing.cameras.alignment import AlignmentCheck, SectionCheck, Spread, Stretch


def make_section(photos: int, start_s: float = 0) -> SectionCheck:
    """正しい場所にある区間。1 秒に 2 枚ずつ選んだ写真が続く。"""
    end_s = start_s + photos / 2
    return SectionCheck(
        start_s=start_s, end_s=end_s, photos=photos, in_place=True, off_m=0.01, turn_deg=0.2
    )


def make_lost_section(photos: int, start_s: float = 600) -> SectionCheck:
    """目印が足りず、正しい場所にあるか分からない区間。"""
    lost = {"in_place": False, "off_m": None, "turn_deg": None}
    return make_section(photos, start_s).model_copy(update=lost)


def make_away_section(photos: int, start_s: float = 500) -> SectionCheck:
    """ずれていると分かった区間。"""
    away = {"in_place": False, "off_m": 2.7, "turn_deg": 25.1}
    return make_section(photos, start_s).model_copy(update=away)


def make_check(**changes) -> AlignmentCheck:
    """どの値も、受け入れる基準ちょうどの確認の結果。"""
    values = {
        "photos": 2000,
        "photos_placed": 1800,
        "unplaced": [Stretch(start_s=900, end_s=999.5, photos=200)],
        "sections": [make_section(1764), make_lost_section(36)],
        "photos_checked": 1000,
        "photos_doubtful": 50,
        "landmarks_tried": 47,
        "landmarks": 30,
        "close": 24,
        "close_m": 0.1,
        "position_m_of_close": Spread(median=0.011, p90=0.022, max=0.033),
        "rotation_deg_of_close": Spread(median=0.44, p90=0.55, max=0.66),
        "position_m": Spread(median=0.077, p90=1.55, max=8.8),
        "rotation_deg": Spread(median=0.99, p90=5, max=101),
        "worst": [],
    }
    return AlignmentCheck(**{**values, **changes})


def test_accepts_when_the_photos_are_where_they_should_be() -> None:
    """目印のほうが間違った場所に置かれていても、写真が正しい場所にあれば受け入れる。"""
    answer = ALIGNMENT_ACCEPTANCE.rule(make_check())
    assert answer.accept
    for part in (
        "2000 枚のうち 1800 枚（90.0%）の位置が求まり、",
        "1764 枚（98.0%）は正しい場所にある",
        "目印は 30 枚の位置が求まり",
        "1000 枚のうち 50 枚（5.0%）では、外れた目印のほうが多い",
        "位置が求まらないのは、動画の 900.0〜999.5 秒の 200 枚。",
    ):
        assert part in answer.reason
    assert answer.reason.endswith(
        "正しい場所にあると分からないのは、動画の 600.0〜618.0 秒の 36 枚（目印が足りない）"
    )


@pytest.mark.parametrize(
    "changes",
    [
        {"photos": 2001},
        {"landmarks": 29},
        {"photos_doubtful": 51},
        {"sections": [make_section(1763), make_lost_section(37)]},
    ],
)
def test_does_not_accept_when_one_of_the_values_is_worse(changes: dict) -> None:
    assert not ALIGNMENT_ACCEPTANCE.rule(make_check(**changes)).accept


@pytest.mark.parametrize(("lost", "in_place"), [(50, True), (51, False)])
def test_a_large_part_of_the_walk_has_to_be_checked(lost: int, in_place: bool) -> None:
    """割合は小さくても、部屋 1 つ分が間違った場所にあるかもしれない。"""
    sections = [make_section(9000 - lost), make_lost_section(lost)]
    check = make_check(photos=10000, photos_placed=9000, sections=sections)
    assert is_walk_in_place(check) == in_place
    assert ALIGNMENT_ACCEPTANCE.rule(check).accept == in_place


@pytest.mark.parametrize(("lost", "in_place"), [(36, True), (37, False)])
def test_only_a_few_photos_may_be_somewhere_unknown(lost: int, in_place: bool) -> None:
    sections = [make_section(1800 - lost), *[make_lost_section(1)] * lost]
    assert is_walk_in_place(make_check(sections=sections)) == in_place


def test_a_place_known_to_be_wrong_is_never_left() -> None:
    """何枚も続かなくても、直し方が分かっている。"""
    check = make_check(sections=[make_section(1799), make_away_section(1)])
    assert not is_walk_in_place(check)
    answer = ALIGNMENT_ACCEPTANCE.rule(check)
    assert not answer.accept
    assert "1 枚（2.7 m・25.1 度ずれている）" in answer.reason


def test_nothing_is_pointed_out_when_every_photo_is_where_it_should_be() -> None:
    check = make_check(photos_placed=2000, unplaced=[], sections=[make_section(2000)])
    assert ALIGNMENT_ACCEPTANCE.rule(check).reason.endswith("、5% 以下）")


def test_lists_the_longest_places_first() -> None:
    places = [
        make_lost_section(2, 200),
        make_away_section(5),
        make_lost_section(3, 300),
        make_lost_section(4, 400),
    ]
    assert list_places(places) == (
        "動画の 500.0〜502.5 秒の 5 枚（2.7 m・25.1 度ずれている）、"
        "動画の 400.0〜402.0 秒の 4 枚（目印が足りない）、"
        "動画の 300.0〜301.5 秒の 3 枚（目印が足りない） など 4 か所"
    )
    assert list_places(places[1:]).endswith("動画の 300.0〜301.5 秒の 3 枚（目印が足りない）")
    assert list_places([Stretch(start_s=19.7, end_s=19.7, photos=1)]) == "動画の 19.7 秒の 1 枚"


def test_the_question_shows_the_material() -> None:
    text = ALIGNMENT_ACCEPTANCE.question(make_check()).text
    values = ("2000", "1800", "1764", "36", "1000", "50", "47", "30", "24", "0.022", "1.55", "101")
    for value in values:
        assert value in text
