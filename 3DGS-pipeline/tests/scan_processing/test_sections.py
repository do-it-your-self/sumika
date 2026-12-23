from collections.abc import Sequence
from pathlib import Path

import numpy as np
import pycolmap
import pytest

from scan_processing.cameras.reference import ReferenceScan
from scan_processing.cameras.sections import (
    Fit,
    Landmark,
    Section,
    Walk,
    find_fit,
    find_walk,
    split_walk,
)
from tests.camera_models import PINHOLE, look_from, make_model

STILL = pycolmap.Sim3d()
MOVED = pycolmap.Sim3d(
    1.5, pycolmap.Rotation3d(np.array([0, np.radians(30), 0])), np.array([4, 0.5, -2])
)
"""間違った場所に置かれた区間が、正しい場所からどう動いているか。"""
CORNERS = [(0, 0, 0), (2, 0, 0), (2, 0, 3), (0, 0, 3), (1, 1, 1)]


def make_landmark(
    center: Sequence[float],
    moved: pycolmap.Sim3d = MOVED,
    seen_with: dict[int, int] | None = None,
) -> Landmark:
    known = look_from(center, turn_deg=70 * center[0])
    return Landmark(
        name=f"images/{center}.png",
        found=moved.transform_camera_world(known),
        known=known,
        seen_with=seen_with or {0: 10},
    )


def same(transform: pycolmap.Sim3d, other: pycolmap.Sim3d) -> bool:
    corners = np.array(CORNERS, float)
    return np.abs(transform * corners - other * corners).max() < 1e-6


def test_a_walk_is_cut_where_the_place_jumps() -> None:
    steps = [(0, 0), (1, 1), (2, 5), (3, 6), (4, 6), (5, 2)]
    assert split_walk([(t, np.array([x, 0, 0])) for t, x in steps]) == [
        range(0, 2),
        range(2, 5),
        range(5, 6),
    ]


@pytest.mark.parametrize(
    ("elapsed_s", "distance_m", "cut"),
    [
        (0.5, 2.9, False),  # 位置の揺れ
        (0.5, 3.1, True),
        (2, 5.9, False),  # 歩いて行ける
        (2, 6.1, True),
        (9.9, 3.1, False),
        (10.1, 0, True),  # 長く空いたので、つながっているか分からない
    ],
)
def test_a_walk_is_cut_only_where_nobody_could_walk(
    elapsed_s: float, distance_m: float, cut: bool
) -> None:
    steps = [(0, np.zeros(3)), (elapsed_s, np.array([0, 0, distance_m]))]
    assert len(split_walk(steps)) == 1 + cut


def test_finds_how_to_move_a_section_back() -> None:
    fit = find_fit([make_landmark(corner) for corner in CORNERS], (0,))
    assert same(fit.transform, MOVED.inverse())
    assert (fit.sections, fit.landmarks, fit.close) == ((0,), 5, 5)
    assert fit.scale == pytest.approx(1 / 1.5)
    assert fit.turn_deg == pytest.approx(30)
    assert fit.miss(make_landmark((9, 9, 9))) == pytest.approx(0)


def test_landmarks_in_a_wrong_place_do_not_disturb_the_others() -> None:
    turned = pycolmap.Sim3d(1, pycolmap.Rotation3d(np.array([0, 1.0, 0])), np.zeros(3))
    shifted = pycolmap.Sim3d(1.5, MOVED.rotation, np.array([9, 0.5, -2]))
    landmarks = [
        make_landmark((1, 0, 1), turned),
        make_landmark((2, 1, 2), shifted),
        *(make_landmark(corner) for corner in CORNERS),
    ]
    fit = find_fit(landmarks, (0,))
    assert same(fit.transform, MOVED.inverse())
    assert (fit.landmarks, fit.close) == (7, 5)
    assert fit.miss(landmarks[1]) == pytest.approx(5 / 1.5)


@pytest.mark.parametrize(
    "others", [[], [make_landmark((1, 0, 1), STILL)], [make_landmark((1, 0, 1), seen_with={1: 9})]]
)
def test_three_landmarks_have_to_agree(others: list[Landmark]) -> None:
    agreeing = [make_landmark(corner) for corner in CORNERS[:3]]
    assert find_fit([*agreeing, *others], (0,)) is not None
    assert find_fit([*agreeing[:2], *others], (0,)) is None


@pytest.mark.parametrize(("away_m", "close"), [(0.24, 6), (0.26, 5)])
def test_a_landmark_counts_only_when_it_is_near_its_known_place(away_m: float, close: int) -> None:
    away = MOVED.translation + np.array([1.5 * away_m, 0, 0])
    stray = make_landmark((1, 0, 2), pycolmap.Sim3d(1.5, MOVED.rotation, away))
    fit = find_fit([stray, *(make_landmark(corner) for corner in CORNERS)], (0,))
    assert (fit.landmarks, fit.close) == (6, close)


def test_landmarks_that_agree_only_on_the_turn_do_not_tell_how_to_move() -> None:
    shifts = [np.array(shift, float) for shift in [(0, 0, 0), (9, 0, 2), (-5, 4, 7)]]
    landmarks = [
        make_landmark(corner, pycolmap.Sim3d(1.5, MOVED.rotation, shift))
        for corner, shift in zip(CORNERS, shifts, strict=False)
    ]
    assert find_fit(landmarks, (0,)) is None


def test_fits_again_while_more_landmarks_agree() -> None:
    """先へ行くほど大きくなっていく区間。初めの見当では、4 枚しか重ならない。"""
    landmarks = [
        make_landmark(
            (x, 0, 0), pycolmap.Sim3d(1, pycolmap.Rotation3d(), np.array([0.036 * x**2, 0, 0]))
        )
        for x in np.linspace(0, 10, 7)
    ]
    assert find_fit(landmarks, (0,)).close == 5


def test_a_landmark_belongs_to_the_sections_that_see_most_of_its_points() -> None:
    def fit(seen_with: dict[int, int], sections: tuple[int, ...]) -> Fit | None:
        return find_fit([make_landmark(c, seen_with=seen_with) for c in CORNERS], sections)

    assert fit({0: 6, 1: 4}, (0,)) is not None
    assert fit({0: 5, 1: 5}, (0,)) is None
    assert fit({0: 5, 1: 5}, (0, 1)) is not None
    assert make_landmark((0, 0, 0), seen_with={0: 3, 4: 7}).section == 4


def test_landmarks_in_one_place_do_not_tell_the_size() -> None:
    close_together = [(0, 0, 0), (0.3, 0, 0), (0, 0, 0.3)]
    fit = find_fit([make_landmark(center) for center in close_together], (0,))
    assert fit.scale == 1
    # 大きさは変えずに、真ん中が重なるように動かす
    found = [make_landmark(center).found.tgt_origin_in_src() for center in close_together]
    middle = np.mean(close_together, axis=0)
    assert fit.transform * np.mean(found, axis=0) == pytest.approx(middle)


def make_reference(poses: dict[str, pycolmap.Rigid3d]) -> ReferenceScan:
    return ReferenceScan(Path("reference"), PINHOLE, poses)


def test_measures_every_section_with_the_landmarks_it_sees() -> None:
    """正しい場所、間違った場所、目印の無い場所の順に、10 枚ずつ歩く。"""
    known, moves = {}, {}
    for index in range(30):
        # 並べるのは、名前の順ではなく、撮った順
        name = f"{29 - index:06}.jpg"
        known[name] = look_from([0.2 * index, 0, 0])
        moves[name] = [STILL, MOVED, pycolmap.Sim3d(1, pycolmap.Rotation3d(), [0, 9, 0])][
            index // 10
        ]
    landmarks = {f"images/{index}.png": look_from([0.2 * index, 1, 1]) for index in range(20)}
    moves |= {name: [STILL, MOVED][index // 10] for index, name in enumerate(landmarks)}
    poses = {
        name: moves[name].transform_camera_world(pose)
        for name, pose in {**dict(reversed(known.items())), **landmarks}.items()
    }
    names = list(known)
    together = [{f"images/{index}.png", names[index]} for index in range(20)]
    together.append({"images/lonely.png", "images/3.png"})
    poses["images/lonely.png"] = look_from([1, 1, 1])
    landmarks["images/lonely.png"] = look_from([1, 1, 1])
    model = make_model(poses, seen_together=together)
    times = {name: 0.5 * index for index, name in enumerate(known)}

    walk = find_walk(model, times, make_reference(landmarks))
    assert [section.photos for section in walk.sections] == [
        tuple(names[:10]),
        tuple(names[10:20]),
        tuple(names[20:]),
    ]
    assert [(s.number, s.start_s, s.end_s) for s in walk.sections] == [
        (0, 0, 4.5),
        (1, 5, 9.5),
        (2, 10, 14.5),
    ]
    assert [section.in_place for section in walk.sections] == [True, False, False]
    assert same(walk.sections[1].fit.transform, MOVED.inverse())
    centers = 0.2 * np.arange(10, 20)[:, None] * [1, 0, 0]
    moved_by = np.linalg.norm(MOVED * centers - centers, axis=1)
    assert walk.sections[1].moves_m == pytest.approx(np.median(moved_by))
    assert walk.sections[2].fit is None
    # 動画の写真と同じ点を写していない目印は、どの区間のずれも教えない
    assert len(walk.landmarks) == 20
    assert walk.unchecked() == [walk.sections[1:]]


def make_section(number: int, transform: pycolmap.Sim3d | None, moves_m: float = 9) -> Section:
    fit = None
    if transform is not None:
        fit = Fit((number,), transform, landmarks=5, close=5)
    return Section(number, (f"{number:06}.jpg",), number, number, fit, moves_m)


@pytest.mark.parametrize(
    ("moves_m", "turn_deg", "in_place"),
    [(0.04, 0.9, True), (0.06, 0.9, False), (0.04, 1.1, False)],
)
def test_a_section_that_hardly_moves_is_in_place(
    moves_m: float, turn_deg: float, in_place: bool
) -> None:
    turn = pycolmap.Rotation3d(np.array([0, np.radians(turn_deg), 0]))
    section = make_section(0, pycolmap.Sim3d(1, turn, np.zeros(3)), moves_m)
    assert section.in_place == in_place


def test_groups_the_sections_that_are_not_known_to_be_in_place() -> None:
    sections = [
        make_section(0, None),
        make_section(1, STILL, moves_m=0),
        make_section(2, MOVED),
        make_section(3, None),
        make_section(4, STILL, moves_m=0),
    ]
    assert Walk(tuple(sections), ()).unchecked() == [(sections[0],), tuple(sections[2:4])]


def test_tries_the_moves_of_the_nearest_sections() -> None:
    sections = [
        make_section(0, MOVED),
        make_section(1, STILL),
        make_section(2, None),
        make_section(3, None),
        make_section(4, MOVED),
        make_section(5, STILL),
        make_section(6, None),
    ]
    walk = Walk(tuple(sections), ())
    assert [fit.sections for fit in walk.fits_for(sections[2])] == [(1,), (4,)]
    assert [fit.sections for fit in walk.fits_for(sections[3])] == [(1,), (4,)]
    assert [fit.sections for fit in walk.fits_for(sections[6])] == [(5,)]


def test_tries_the_undecided_sections_next_to_each_other_as_one() -> None:
    # 区間 1 と 2 には 2 枚ずつ、区間 3 には 1 枚だけ。区間 5 は、離れているので一緒にしない
    counts = {1: 2, 2: 2, 3: 1, 5: 2}
    centers = iter([(x, 0, z) for x in range(3) for z in range(3)])
    landmarks = [
        make_landmark(next(centers), seen_with={number: 10})
        for number, count in counts.items()
        for _ in range(count)
    ]
    decided = {0: STILL, 4: STILL}
    sections = [make_section(number, decided.get(number)) for number in range(6)]
    walk = Walk(tuple(sections), tuple(landmarks))
    assert [fit.sections for fit in walk.fits_for(sections[1])] == [(0,), (4,), (1, 2), (1, 2, 3)]
    assert [fit.sections for fit in walk.fits_for(sections[3])] == [(0,), (4,), (1, 2, 3), (2, 3)]
    assert [fit.sections for fit in walk.fits_for(sections[5])] == [(4,)]
    assert same(walk.fits_for(sections[3])[-1].transform, MOVED.inverse())
