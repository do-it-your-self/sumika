"""画像に写った物 1 つを、枠と点で指して切り抜く。"""

import json
import tempfile
from collections.abc import Iterator, Sequence
from dataclasses import asdict, dataclass
from pathlib import Path

import numpy as np
from PIL import Image

from scan_processing.other_environment import read_pictures

type Box = tuple[int, ...]
"""左、上、右、下。"""
type Point = tuple[int, ...]
"""左からと、上から。"""


@dataclass(frozen=True)
class Pointing:
    """画像のどれを切り抜くか。画素の位置で書く。"""

    box: Box
    include: tuple[Point, ...] = ()
    """切り抜く物の中の点。"""
    exclude: tuple[Point, ...] = ()
    """切り抜かない所の点。"""


def segment_boxes(
    python: str, weights: Path, targets: Sequence[tuple[Path, Pointing]]
) -> Iterator[np.ndarray]:
    """targets の順に、切り抜いた画素が True の、画像と同じ大きさの配列を返す。

    python は、切り抜き用の環境の Python。weights は、SAM 3 の重みのフォルダー。
    """
    request, shapes = [], []
    for path, pointing in targets:
        request.append({"picture": str(path.resolve()), **asdict(pointing)})
        with Image.open(path) as picture:
            shapes.append((picture.height, picture.width))
    with tempfile.TemporaryDirectory() as directory:
        request_path = Path(directory) / "request.json"
        request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        for mask in read_pictures(python, "segment_boxes", [weights, request_path], shapes):
            yield mask.astype(bool)
