from pathlib import Path

import numpy as np
import pytest
from PIL import Image, ImageDraw

from scan_pipeline.installed_tools import InstalledTools
from scan_processing.labels.box_segmentation import Pointing, segment_boxes


def test_cuts_out_what_the_box_and_the_points_show(tools: InstalledTools, work_dir: Path) -> None:
    """画像の大きさが違っても、点があってもなくても、指した 1 つだけが切り抜ける。"""
    for name, size in (("a.png", (640, 480)), ("b.png", (480, 640))):
        picture = Image.new("RGB", size, (225, 225, 220))
        pen = ImageDraw.Draw(picture)
        pen.ellipse([80, 100, 240, 260], fill=(205, 25, 25))
        pen.rectangle([300, 300, 440, 420], fill=(25, 45, 190))
        picture.save(work_dir / name)
    ball, box = (80, 100, 240, 260), (300, 300, 440, 420)
    both = Pointing((70, 90, 450, 430), include=((370, 360),), exclude=((160, 180),))
    targets = [("a.png", Pointing(ball)), ("b.png", Pointing(box)), ("a.png", both)]
    masks = segment_boxes(
        tools.segmentation_python,
        tools.sam3_weights,
        [(work_dir / name, pointing) for name, pointing in targets],
    )
    shapes = ((480, 640), (640, 480), (480, 640))
    inside = [np.pi / 4 * 160 * 160, 140 * 120, 140 * 120]
    for mask, shape, place, area in zip(masks, shapes, (ball, box, box), inside, strict=True):
        assert (mask.shape, mask.dtype) == (shape, bool)
        left, top, right, bottom = place
        # 外の点を付けても、外の物の縁が細く残ることがある
        assert mask[top : bottom + 1, left : right + 1].sum() == pytest.approx(area, rel=0.05)
        assert mask.sum() == pytest.approx(area, rel=0.08)
