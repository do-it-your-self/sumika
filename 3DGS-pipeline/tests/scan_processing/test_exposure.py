from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np
import pycolmap
import pytest
from PIL import Image

from scan_processing.training import exposure
from scan_processing.training.exposure import (
    match_brightness,
    measure_gain,
    measure_gains,
    read_gains,
    write_gains,
)
from tests.camera_models import look_from, make_model

PICTURE = np.random.default_rng(0).integers(40, 180, (60, 80, 3)).astype(np.uint8)
GAIN = [1.2, 0.8, 1.0]


def brighten(picture: np.ndarray) -> np.ndarray:
    return (picture * GAIN).round().astype(np.uint8)


def test_finds_how_much_brighter_each_color_of_the_photo_is() -> None:
    assert measure_gain(brighten(PICTURE), PICTURE).tolist() == pytest.approx(GAIN, abs=0.01)


def test_a_place_that_looks_different_does_not_change_the_gain() -> None:
    photo = brighten(PICTURE)
    photo[:20] = 230
    assert measure_gain(photo, PICTURE).tolist() == pytest.approx(GAIN, abs=0.1)


@pytest.mark.parametrize("crushed", [255, 3])
@pytest.mark.parametrize("which", ["photo", "picture"])
def test_places_too_bright_or_too_dark_are_not_compared(crushed: int, which: str) -> None:
    pair = {"photo": brighten(PICTURE), "picture": PICTURE.copy()}
    # 1 つの色だけがつぶれていても、ほかの色の比べ方が変わってしまう
    pair[which][:40, :, 0] = crushed
    pair["photo"][:40, :, 1] = 200
    assert measure_gain(**pair).tolist() == pytest.approx(GAIN, abs=0.01)


def test_a_photo_with_almost_nothing_to_compare_is_left_as_it_is() -> None:
    photo = brighten(PICTURE)
    photo[1:] = 255
    photo[0, 40:] = 255
    assert measure_gain(photo, PICTURE).tolist() == [1, 1, 1]


def test_the_photo_gets_the_brightness_of_the_splat() -> None:
    photo = np.array([[[120, 80, 250]]], np.uint8)
    matched = match_brightness(photo, np.array([1.2, 0.8, 0.5]))
    assert matched.dtype == np.uint8
    assert matched.tolist() == [[[100, 100, 255]]]


def test_reads_the_gains_it_wrote(work_dir: Path) -> None:
    gains = {"000030.jpg": np.array(GAIN), "000060.jpg": np.array([0.91234, 1, 1.5])}
    write_gains(work_dir / "gains.csv", gains)
    read = read_gains(work_dir / "gains.csv")
    assert [*read] == [*gains]
    assert read["000030.jpg"].tolist() == GAIN
    assert read["000060.jpg"].tolist() == [0.9123, 1, 1.5]


def test_compares_each_photo_with_the_splat_drawn_small(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    camera = pycolmap.Camera(model="PINHOLE", width=960, height=600, params=[500, 500, 480, 300])
    brightness = {"000060.jpg": 80, "000030.jpg": 120}
    (work_dir / "images").mkdir()
    for name, value in brightness.items():
        Image.new("RGB", (960, 600), (value, value, 100)).save(work_dir / "images" / name)
    (work_dir / "sparse" / "0").mkdir(parents=True)
    make_model({name: look_from([0, 0, 0]) for name in brightness}, camera).write(
        work_dir / "sparse" / "0"
    )

    def draw(
        _python: str, splat: Path, model: pycolmap.Reconstruction, names: Sequence[str]
    ) -> Iterator[np.ndarray]:
        assert splat == Path("splat.ply")
        for name in names:
            camera = model.camera(model.find_image_with_name(name).camera_id)
            assert camera.params.tolist() == [250, 250, 240, 150]
            yield np.full((camera.height, camera.width, 3), 100, np.uint8)

    monkeypatch.setattr(exposure, "render_photos", draw)
    gains = dict(measure_gains("python", Path("splat.ply"), work_dir))
    assert gains["000030.jpg"].tolist() == pytest.approx([1.2, 1.2, 1], abs=0.02)
    assert gains["000060.jpg"].tolist() == pytest.approx([0.8, 0.8, 1], abs=0.02)
