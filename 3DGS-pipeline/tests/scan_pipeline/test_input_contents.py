from collections.abc import Callable
from pathlib import Path

import pytest

from scan_pipeline.input_contents import describe_contents
from scan_pipeline.locations import ScanInputs


@pytest.fixture
def inputs(work_dir: Path) -> ScanInputs:
    video = work_dir / "walk.mov"
    video.write_bytes(b"video")
    reference = work_dir / "reference"
    (reference / "images").mkdir(parents=True)
    (reference / "images" / "1.jpg").write_bytes(b"123")
    (reference / "images" / "2.jpg").write_bytes(b"4567")
    (reference / "sparse" / "0").mkdir(parents=True)
    (reference / "sparse" / "0" / "cameras.bin").write_bytes(b"camera")
    (reference / "sparse" / "0" / "images.bin").write_bytes(b"x=1.0")
    return ScanInputs(video, reference)


def test_a_large_file_is_told_apart_by_its_size(inputs: ScanInputs) -> None:
    contents = describe_contents(inputs)
    assert contents["video"] == 5
    assert contents["reference"]["images"] == 7


@pytest.mark.parametrize(
    "change",
    [
        lambda model: (model / "images.bin").write_bytes(b"x=1.1"),
        lambda model: (model / "images.bin").rename(model / "images.txt"),
        lambda model: (model / "frames.bin").touch(),
    ],
    ids=["same size", "another name", "another file"],
)
def test_poses_are_told_apart_even_when_the_size_is_the_same(
    inputs: ScanInputs, change: Callable[[Path], object]
) -> None:
    before = describe_contents(inputs)
    change(inputs.reference / "sparse" / "0")
    after = describe_contents(inputs)
    assert before["reference"]["sparse/0"] != after["reference"]["sparse/0"]
    assert before["reference"]["images"] == after["reference"]["images"]
    assert before["video"] == after["video"]


def test_a_file_that_is_not_a_part_of_the_reference_does_not_matter(inputs: ScanInputs) -> None:
    before = describe_contents(inputs)
    (inputs.reference / "desktop.ini").write_bytes(b"icon")
    (inputs.reference / "sparse" / "notes.txt").write_bytes(b"notes")
    (inputs.reference / "sparse" / "0" / "old").mkdir()
    assert describe_contents(inputs) == before


def test_an_input_that_was_put_away_is_left_out(inputs: ScanInputs) -> None:
    inputs.video.unlink()
    assert describe_contents(inputs).keys() == {"reference"}
    assert describe_contents(ScanInputs(inputs.video, inputs.video)) == {}
