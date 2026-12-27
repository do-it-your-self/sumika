from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest

from app.scan_loading.colmap import ColmapCamera, ColmapImage, read_cameras, read_images
from tests.sample_artifacts import pack_cameras, pack_images


@pytest.fixture
def file() -> Iterator[Path]:
    with TemporaryDirectory() as directory:
        yield Path(directory) / "model.bin"


def test_every_camera_is_read(file: Path):
    file.write_bytes(
        pack_cameras((1, 1, 400, 200, [100.0, 110.0, 200.0, 90.0]), (5, 1, 30, 20, [1, 2, 3, 4]))
    )

    assert read_cameras(file) == [
        ColmapCamera(id=1, width=400, height=200, params=(100, 110, 200, 90)),
        ColmapCamera(id=5, width=30, height=20, params=(1, 2, 3, 4)),
    ]


def test_camera_with_lens_distortion_is_refused(file: Path):
    opencv = 4
    file.write_bytes(pack_cameras((1, opencv, 400, 200, [100, 100, 200, 100, 0.1, 0, 0, 0])))

    with pytest.raises(ValueError, match="PINHOLE ではありません"):
        read_cameras(file)


def test_images_are_read_past_the_points_seen_in_them(file: Path):
    file.write_bytes(
        pack_images(
            ("000010.jpg", 1, [1.0, 2.0, 3.0, 4.0, 5.0, 6.0, 7.0], 3),
            ("000020.jpg", 2, [0.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0.0], 0),
        )
    )

    assert read_images(file) == [
        ColmapImage("000010.jpg", 1, rotation=(1, 2, 3, 4), translation=(5, 6, 7)),
        ColmapImage("000020.jpg", 2, rotation=(0, 1, 0, 0), translation=(0, 0, 0)),
    ]
