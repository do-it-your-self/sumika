import json
from pathlib import Path

import numpy as np

from scan_processing.labels.files import (
    NO_LABEL,
    Box,
    LabeledSplats,
    LabelTable,
    SplatLabel,
    SplatObject,
    describe_file,
    read_labels,
    write_labels,
)

CHAIR = SplatLabel(id=200, name="chair", ja="椅子", kind="object")


def test_writes_what_the_viewer_reads(work_dir: Path) -> None:
    (work_dir / "splat.sog").write_bytes(b"abc")
    chair = SplatObject(id=300, label=200, splats=2, box=Box(min=(0, 1, 2), max=(3, 4, 5.5)))
    written = LabeledSplats(
        np.array([200, 0, 200]),
        np.array([300, 0, 300]),
        LabelTable(
            splat=describe_file(work_dir / "splat.sog"),
            splats=3,
            labels=[NO_LABEL, CHAIR],
            objects=[chair],
            method={"photos": 2},
        ),
    )
    write_labels(work_dir, written)
    assert (work_dir / "splat-labels.bin").read_bytes() == bytes([200, 0, 200])
    # 1 粒 2 バイトで、下の桁が先
    objects = (work_dir / "splat-labels-objects.bin").read_bytes()
    assert objects == bytes([44, 1, 0, 0, 44, 1])
    assert json.loads((work_dir / "splat-labels.json").read_text(encoding="utf-8")) == {
        "format": "splat-labels/1",
        "splat": {
            "file": "splat.sog",
            "sha256": "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad",
        },
        "splats": 3,
        "labels": [
            {"id": 0, "name": "unknown", "ja": "不明", "kind": "unknown"},
            {"id": 200, "name": "chair", "ja": "椅子", "kind": "object"},
        ],
        "objects": [
            {"id": 300, "label": 200, "splats": 2, "box": {"min": [0, 1, 2], "max": [3, 4, 5.5]}}
        ],
        "method": {"photos": 2},
    }
    read = read_labels(work_dir)
    assert read.table == written.table
    assert (read.labels.tolist(), read.objects.tolist()) == ([200, 0, 200], [300, 0, 300])
