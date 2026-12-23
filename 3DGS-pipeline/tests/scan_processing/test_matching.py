from pathlib import Path

from PIL import Image

from scan_processing.cameras.matching import choose_pairs, guess_camera

NAMES = [f"{frame:06}.jpg" for frame in range(0, 120, 10)]


def pair_steps(pairs: list[tuple[str, str]]) -> dict[int, list[int]]:
    """何枚先の写真と組にしたかごとの、始めの写真の順番。"""
    steps = {}
    for first, second in pairs:
        start = NAMES.index(first)
        steps.setdefault(NAMES.index(second) - start, []).append(start)
    return steps


def test_pairs_photos_that_are_close_in_time_and_ones_that_may_show_the_same_place() -> None:
    assert pair_steps(choose_pairs(NAMES, nearby=5, revisit_every=3)) == {
        # すぐ近くの全部
        1: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10],
        2: [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
        3: [0, 1, 2, 3, 4, 5, 6, 7, 8],
        4: [0, 1, 2, 3, 4, 5, 6, 7],
        5: [0, 1, 2, 3, 4, 5, 6],
        # 間隔を 2 倍ずつ広げたもの
        8: [0, 1, 2, 3],
        # 3 枚ごとの写真の総当たり
        6: [0, 3],
        9: [0],
    }


def test_a_pair_is_chosen_only_once() -> None:
    pairs = choose_pairs(NAMES, nearby=8, revisit_every=1)
    assert len(pairs) == len(set(pairs)) == 66


def test_the_first_camera_has_no_distortion_and_uses_the_long_side(work_dir: Path) -> None:
    photo = work_dir / "tall.jpg"
    Image.new("L", (60, 100)).save(photo)
    camera = guess_camera(photo, focal_ratio=0.5)
    assert camera.model_name == "OPENCV"
    assert (camera.width, camera.height) == (60, 100)
    assert camera.params.tolist() == [50, 50, 30, 50, 0, 0, 0, 0]
