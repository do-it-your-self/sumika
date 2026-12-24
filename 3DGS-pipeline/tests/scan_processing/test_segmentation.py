import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.errors import ProcessingError
from scan_processing.labels.catalog import Label, LabelKind
from scan_processing.labels.segmentation import segment_photos

BALL = Label(id=30, name="ball", ja="ボール", kind=LabelKind.OBJECT, prompt="red ball")
BOX = Label(id=201, name="box", ja="箱", kind=LabelKind.OBJECT, prompt="blue square")
GIRAFFE = Label(id=5, name="giraffe", ja="キリン", kind=LabelKind.OBJECT, prompt="giraffe")
LABELS = [GIRAFFE, *[GIRAFFE.model_copy(update={"id": number}) for number in range(6, 13)]]


def draw(path: Path, size: tuple[int, int], ball: list[int], box: list[int]) -> None:
    picture = Image.new("RGB", size, (225, 225, 220))
    pen = ImageDraw.Draw(picture)
    pen.ellipse(ball, fill=(205, 25, 25))
    pen.rectangle(box, fill=(25, 45, 190))
    picture.save(path)


def test_finds_the_named_objects_in_each_photo(tools: InstalledTools, work_dir: Path) -> None:
    """名前が 9 個以上あっても、写真の大きさが違っても、写っている物の番号が付く。"""
    places = {
        "a.png": ((640, 480), [80, 100, 240, 260], [380, 200, 540, 360]),
        "b.png": ((480, 640), [250, 380, 430, 560], [40, 60, 200, 220]),
    }
    for name, place in places.items():
        draw(work_dir / name, *place)
    found = segment_photos(
        tools.segmentation_python,
        tools.sam3_weights,
        [work_dir / name for name in places],
        [*LABELS, BALL, BOX],
        0.4,
    )
    for painted, (size, ball, box) in zip(found, places.values(), strict=True):
        assert painted.shape == size[::-1]
        assert {*np.unique(painted).tolist()} == {0, BALL.id, BOX.id}
        for label, corners in ((BALL, ball), (BOX, box)):
            rows, columns = np.nonzero(painted == label.id)
            seen = [columns.min(), rows.min(), columns.max(), rows.max()]
            assert seen == pytest.approx(corners, abs=6)


def test_tells_why_nothing_was_found(work_dir: Path) -> None:
    draw(work_dir / "a.png", (64, 48), [5, 5, 20, 20], [30, 5, 45, 20])
    # この環境の Python には、切り抜きに使うライブラリーが無い
    with pytest.raises(ProcessingError, match="No module named"):
        list(segment_photos(sys.executable, work_dir, [work_dir / "a.png"], [BALL], 0.4))
