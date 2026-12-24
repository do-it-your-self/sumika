from collections.abc import Collection

import numpy as np
import pytest

from scan_processing.cameras.strays import Stray, find_strays

STEP_S = 0.5


def find(
    away: dict[int, float], *, count: int = 120, speed: float = 0.0, missing: Collection[int] = ()
) -> list[Stray]:
    """まっすぐ歩いて撮った写真のうち、away の番号の写真だけを、横に離して置く。"""
    centers, times = {}, {}
    for index in range(count):
        if index not in missing:
            name = f"{index:06}.jpg"
            centers[name] = np.array([speed * STEP_S * index, 0, away.get(index, 0)])
            times[name] = STEP_S * index
    # 撮った順とは違う順で渡す
    return find_strays(dict(reversed(centers.items())), times, gap_s=2)


def photos(*numbers: int) -> tuple[str, ...]:
    return tuple(f"{number:06}.jpg" for number in numbers)


def test_finds_photos_that_are_away_from_the_ones_around_them() -> None:
    [stray] = find({60: 3, 61: 5, 62: 4})
    assert stray.photos == photos(60, 61, 62)
    assert stray.away_m == pytest.approx(4)
    assert (stray.before, stray.after) == photos(59, 63)


@pytest.mark.parametrize(("away_m", "found"), [(1.9, False), (2.1, True)])
def test_a_photo_a_little_away_belongs_to_the_walk(away_m: float, found: bool) -> None:
    assert bool(find({60: away_m})) == found


def test_walking_far_is_not_straying() -> None:
    assert find({}, speed=1.5) == []


def test_a_long_stay_somewhere_else_is_a_part_of_the_walk() -> None:
    [short] = find({index: 5 for index in range(41, 79)})
    assert short.photos == photos(*range(41, 79))
    long = find({index: 5 for index in range(20, 100)})
    assert not {name for stray in long for name in stray.photos} & {*photos(*range(30, 90))}


def test_does_not_judge_a_photo_by_a_few_others() -> None:
    # 端から 3 枚目の写真と見比べられるのは、前後の 2 枚ずつだけ
    assert find({2: 9}) == []
    [stray] = find({3: 9})
    assert stray.photos == photos(3)


def test_photos_taken_apart_are_told_separately() -> None:
    [first, second] = find({60: 5, 66: 5}, missing=range(61, 66))
    assert (first.photos, first.after) == (photos(60), "000066.jpg")
    assert (second.photos, second.before) == (photos(66), "000060.jpg")
    [together] = find({60: 5, 64: 5}, missing=range(61, 64))
    assert together.photos == photos(60, 64)
