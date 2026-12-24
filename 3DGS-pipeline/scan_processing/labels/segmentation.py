"""写真に写った物を、名前ごとに切り抜く。"""

import json
import tempfile
from collections.abc import Iterator, Sequence
from pathlib import Path

import numpy as np
from PIL import Image

from scan_processing.labels.catalog import Label, LabelKind
from scan_processing.other_environment import read_pictures


def segment_photos(
    python: str, weights: Path, photos: Sequence[Path], labels: Sequence[Label], threshold: float
) -> Iterator[np.ndarray]:
    """画素ごとの名前の番号を、photos の順に、写真と同じ大きさで返す。0 は、どの名前でもない画素。

    python は、切り抜き用の環境の Python。weights は、SAM 3 の重みのフォルダー。
    点数が threshold（0〜1）を超えた切り抜きだけを使う。
    """
    request = {
        "labels": [
            {
                "id": label.id,
                "prompt": label.prompt,
                "is_surface": label.kind is LabelKind.SURFACE,
            }
            for label in labels
        ],
        "threshold": threshold,
        "photos": [str(photo.resolve()) for photo in photos],
    }
    shapes = []
    for path in photos:
        with Image.open(path) as photo:
            shapes.append((photo.height, photo.width))
    with tempfile.TemporaryDirectory() as directory:
        request_path = Path(directory) / "request.json"
        request_path.write_text(json.dumps(request, ensure_ascii=False), encoding="utf-8")
        yield from read_pictures(python, "segment_photos", [weights, request_path], shapes)
