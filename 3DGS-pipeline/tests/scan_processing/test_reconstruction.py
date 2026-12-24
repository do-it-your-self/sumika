import shutil
from pathlib import Path
from types import SimpleNamespace
from typing import Any

import pycolmap
import pytest

from scan_processing.cameras import reconstruction
from scan_processing.cameras.reconstruction import find_misplaced, solve_positions
from scan_processing.errors import ProcessingError
from tests.camera_models import look_from, make_model

STEP_S = 0.5
SWAY = 0.5


def walk(steps: int = 60) -> dict[str, list[float]]:
    """ゆっくり進みながら、左右に振れて撮った写真の位置。

    どの写真も、前後の写真の真ん中から、ほぼ SWAY だけ離れている。
    """
    return {f"{step}.jpg": [0.01 * step, SWAY * (-1) ** step, 0] for step in range(steps)}


def find(
    centers: dict[str, list[float]],
    times: dict[str, float] | None = None,
    points_seen: dict[str, int] | None = None,
) -> set[str]:
    seen = {name: 50 for name in centers} | (points_seen or {})
    model = make_model(
        {name: look_from(center) for name, center in centers.items()}, points_seen=seen
    )
    if times is None:
        times = {name: STEP_S * step for step, name in enumerate(centers)}
    found = find_misplaced(model, times, min_points=50, max_jump=10)
    return {model.image(image_id).name for image_id in found}


@pytest.mark.parametrize(
    ("times_farther", "expected"), [(9, set()), (11, {"7.jpg"}), (1000, {"7.jpg"})]
)
def test_finds_a_photo_that_is_much_farther_than_usual(times_farther: int, expected: set) -> None:
    centers = walk()
    centers["7.jpg"] = [0.07, SWAY * times_farther, 0]
    assert find(centers) == expected


def test_finds_a_photo_that_sees_too_few_points() -> None:
    assert find(walk(), points_seen={"3.jpg": 49, "5.jpg": 50}) == {"3.jpg"}


def test_photos_are_compared_with_the_ones_taken_around_the_same_time() -> None:
    # 60 m 歩いて撮った写真を、モデルには撮った順と違う順で入れる
    centers = {name: [x * 100, y, z] for name, [x, y, z] in walk().items()}
    names = list(centers)
    times = {name: STEP_S * step for step, name in enumerate(names)}
    centers["7.jpg"] = [7, 40, 0]
    mixed = {name: centers[name] for name in [*names[::2], *reversed(names[1::2])]}
    assert find(mixed, times) == {"7.jpg"}


def test_a_place_that_changed_while_no_photo_was_taken_is_not_a_jump() -> None:
    centers = walk()
    times = {name: STEP_S * step for step, name in enumerate(centers)}
    for name in list(centers)[10:]:
        centers[name][2] = 50
        times[name] += 3.5
    assert find(centers, times) == set()


@pytest.mark.parametrize("others", [1, 2])
def test_a_photo_is_not_judged_by_only_one_other_photo(others: int) -> None:
    centers = walk()
    times = {name: STEP_S * step for step, name in enumerate(centers)}
    # 歩き終わってしばらくしてから撮った、離れた写真と、そのあとの写真
    centers["far.jpg"], times["far.jpg"] = [0, 40, 0], 100
    for index in range(others):
        centers[f"after{index}.jpg"], times[f"after{index}.jpg"] = [0, 0, 0], 101 + index
    assert ("far.jpg" in find(centers, times)) == (others == 2)


def names_in(model: pycolmap.Reconstruction) -> set[str]:
    return {image.name for image in model.images.values()}


def solve(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch, models: list[pycolmap.Reconstruction]
) -> set[str]:
    """COLMAP がまとめて求めた結果が models のときに、1 枚ずつ足す前のモデルに残る写真。"""
    before_adding = set()

    def run_colmap(_colmap: str, command: str, options: dict[str, Any]) -> None:
        output = options["output_path"]
        # 途中で切れたときに残るものが、流し直すときに消えるフォルダーの中だけになるようにする
        assert [path.name for path in work_dir.iterdir()] == ["m"]
        if command == "mapper":
            before_adding.update(names_in(pycolmap.Reconstruction(options["input_path"])))
            make_model({name: look_from([0, 0, 0]) for name in walk()}).write(output)
            return
        (output / "project.ini").touch()
        for number, model in enumerate(models):
            (output / str(number)).mkdir()
            model.write(output / str(number))

    monkeypatch.setattr(reconstruction, "run_colmap", run_colmap)
    times = {name: STEP_S * step for step, name in enumerate(walk())}
    model = solve_positions(
        "colmap", Path("matches"), Path("photos"), times, work_dir / "m", min_points=5, max_jump=10
    )
    assert [path.name for path in work_dir.iterdir()] == ["m"]
    # 返すのは、1 枚ずつ足したあとのモデル
    assert names_in(model) == set(walk())
    return before_adding


def test_uses_the_model_with_the_most_photos(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    centers = {name: look_from(center) for name, center in walk().items()}
    parts = [list(centers)[:10], list(centers)[10:50], list(centers)[50:]]
    models = [
        make_model({name: centers[name] for name in names}, points_seen=dict.fromkeys(names, 5))
        for names in parts
    ]
    assert solve(work_dir, monkeypatch, models) == set(parts[1])


def test_misplaced_photos_are_left_out_before_the_others_are_added(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    centers = {name: look_from(center) for name, center in walk().items()}
    seen = {**dict.fromkeys(centers, 5), "3.jpg": 4}
    models = [make_model(centers, points_seen=seen)]
    assert solve(work_dir, monkeypatch, models) == set(centers) - {"3.jpg"}


def test_tells_when_no_photo_could_be_placed(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    with pytest.raises(ProcessingError, match="写真どうしの対応が足りず"):
        solve(work_dir, monkeypatch, [])


def test_continues_from_the_positions_that_were_solved_together(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    model = make_model(
        {name: look_from(center) for name, center in walk().items()},
        points_seen=dict.fromkeys(walk(), 5),
    )
    commands = []

    def run_colmap(_colmap: str, command: str, options: dict[str, Any]) -> None:
        commands.append(command)
        output = options["output_path"]
        if command == "global_mapper":
            output = output / "0"
            output.mkdir()
        elif commands.count("mapper") == 1:
            raise ProcessingError("途中で止まりました")
        else:
            assert names_in(pycolmap.Reconstruction(options["input_path"])) == set(walk())
        model.write(output)

    def run() -> None:
        times = {name: STEP_S * step for step, name in enumerate(walk())}
        folders = (Path("matches"), Path("photos"), times, work_dir / "m")
        solve_positions("colmap", *folders, min_points=5, max_jump=10)

    monkeypatch.setattr(reconstruction, "run_colmap", run_colmap)
    with pytest.raises(ProcessingError):
        run()
    run()
    assert commands == ["global_mapper", "mapper", "mapper"]
    assert not (work_dir / "m" / "unfinished").exists()


def test_goes_on_when_it_was_stopped_while_cleaning_up(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    centers = {name: look_from(center) for name, center in walk().items()}
    models = [make_model(centers, points_seen=dict.fromkeys(centers, 5))]

    def stop(folder: Path) -> None:
        shutil.rmtree(folder / "trusted")
        raise KeyboardInterrupt

    with monkeypatch.context() as patch, pytest.raises(KeyboardInterrupt):
        patch.setattr(reconstruction, "shutil", SimpleNamespace(rmtree=stop))
        solve(work_dir, monkeypatch, models)
    monkeypatch.setattr(reconstruction, "run_colmap", None)
    model = solve_positions(
        "colmap", Path("matches"), Path("photos"), {}, work_dir / "m", min_points=5, max_jump=10
    )
    assert names_in(model) == set(walk())
    assert all(path.is_file() for path in (work_dir / "m").iterdir())


def test_positions_that_were_not_written_completely_are_solved_again(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    (work_dir / "m" / "unfinished" / "trusted").mkdir(parents=True)
    centers = {name: look_from(center) for name, center in walk().items()}
    models = [make_model(centers, points_seen=dict.fromkeys(centers, 5))]
    assert solve(work_dir, monkeypatch, models) == set(centers)
