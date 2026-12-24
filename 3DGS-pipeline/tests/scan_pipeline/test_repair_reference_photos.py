import pytest

from scan_pipeline.decision_points.repair_reference_photos import (
    REPAIR_REFERENCE_PHOTOS,
    ReferenceSearches,
    Search,
    UncheckedStretch,
    UncheckedWalk,
)


def make_stretch(photos: int, seen_in: list[int]) -> UncheckedStretch:
    return UncheckedStretch(start_s=61.5, end_s=93.25, photos=photos, seen_in=seen_in)


def make_walk(*stretches: UncheckedStretch, max_pairs: int = 100_000) -> UncheckedWalk:
    return UncheckedWalk(
        stretches=stretches,
        reference_photos=1000,
        reference_every=3,
        margin=50,
        max_pairs=max_pairs,
    )


def make_search(**changes: int) -> Search:
    values = {"stretch": 0, "first": 0, "last": 299, "reference_every": 3, "photo_every": 2}
    return Search(**{**values, **changes})


def judge(walk: UncheckedWalk) -> list[tuple[int, int, int, int]]:
    """規則の答え。どのひと続きを、基準の写真の何番から何番までと、何枚おきに見比べるか。"""
    answer = REPAIR_REFERENCE_PHOTOS.rule(walk)
    assert {search.reference_every for search in answer.searches} == {3}
    return [(s.stretch, s.first, s.last, s.photo_every) for s in answer.searches]


def find_fault(*searches: Search, max_pairs: int = 10_000) -> str | None:
    walk = make_walk(make_stretch(200, [5]), max_pairs=max_pairs)
    answer = ReferenceSearches(searches=searches, reason="")
    return REPAIR_REFERENCE_PHOTOS.find_fault(walk, answer)


def test_searches_around_the_photos_that_see_the_same_place() -> None:
    walk = make_walk(make_stretch(10, [300, 420]), make_stretch(20, [30]), make_stretch(5, [980]))
    assert judge(walk) == [(0, 250, 470, 1), (1, 0, 80, 1), (2, 930, 999, 1)]


def test_searches_everywhere_when_no_photo_is_known_to_see_the_same_place() -> None:
    assert judge(make_walk(make_stretch(10, []))) == [(0, 0, 999, 1)]


def test_thins_the_longest_stretch_until_the_search_is_small_enough() -> None:
    stretches = [make_stretch(100, []), make_stretch(900, []), make_stretch(100, [500])]
    # 基準の写真は 334 枚と 34 枚。間引かないと 33,400 + 300,600 + 3,400 組になる
    assert [photo_every for *_, photo_every in judge(make_walk(*stretches))] == [1, 5, 1]
    answer = REPAIR_REFERENCE_PHOTOS.rule(make_walk(*stretches))
    assert "3 か所" in answer.reason
    assert "96920 組（100000 組を超えないように" in answer.reason


def test_tells_only_of_the_thinning_that_was_done() -> None:
    answer = REPAIR_REFERENCE_PHOTOS.rule(make_walk(make_stretch(10, [])))
    assert answer.reason.endswith("3340 組")


def test_gives_up_thinning_when_only_one_photo_is_left() -> None:
    assert judge(make_walk(make_stretch(4, []), max_pairs=100)) == [(0, 0, 999, 4)]


def test_the_rule_fits_the_material() -> None:
    walk = make_walk(make_stretch(900, []), make_stretch(100, [500]))
    assert REPAIR_REFERENCE_PHOTOS.find_fault(walk, REPAIR_REFERENCE_PHOTOS.rule(walk)) is None


@pytest.mark.parametrize(
    ("search", "fault"),
    [
        (make_search(stretch=1), "stretch の 1 は"),
        (make_search(first=9, last=8), "first の 9 と last の 8"),
        (make_search(last=1000), "last の 1000 が、0 から 999 まで"),
    ],
)
def test_finds_a_search_that_does_not_fit_the_material(search: Search, fault: str) -> None:
    assert find_fault(make_search()) is None
    assert fault in find_fault(make_search(), search)


def test_finds_a_stretch_that_is_not_searched() -> None:
    assert "stretch の 0 を見比べる基準の写真がありません" in find_fault()


def test_finds_a_search_that_is_too_large() -> None:
    # 基準の写真 100 枚 × 動画の写真 100 枚
    assert find_fault(make_search(), max_pairs=9_600) is None
    assert "10000 組になり、上限の 9500 組" in find_fault(make_search(), max_pairs=9_500)


def test_the_question_shows_the_material() -> None:
    walk = make_walk(make_stretch(77, [412]), max_pairs=54_321)
    text = REPAIR_REFERENCE_PHOTOS.question(walk).text
    for value in ("61.5", "93.25", "77", "412", "1000", "54321"):
        assert value in text
