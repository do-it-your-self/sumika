"""テストで使う、写真の切り抜きまで済んだ、小さなスキャン。"""

from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image
from pydantic import BaseModel

from scan_pipeline.decisions.desk import mark_material
from scan_pipeline.decisions.saved_answers import save_answer
from scan_pipeline.settings import ScanSettings, load_settings
from scan_pipeline.stages.objects_to_keep import STAGES, describe_land, list_objects
from scan_pipeline.workflow.runner import run_stages
from scan_processing.labels.files import (
    NO_LABEL,
    LabeledSplats,
    LabelTable,
    SplatLabel,
    describe_file,
    read_labels,
    write_labels,
)
from scan_processing.labels.objects import split_objects
from tests.camera_models import PINHOLE, look_from, make_model
from tests.scan_pipeline.samples import write_settings
from tests.splat_files import write_splats

WINDOW, CHAIR, GROUND = 26, 30, 4
WINDOW_ID, NEAR_CHAIR, FAR_CHAIR, OUTSIDE_CHAIR = 1, 2, 3, 4
"""物の番号。名前の順、同じ名前の中では粒の多い順。"""
LAND = [[-2, -3], [0.6, -3], [0.6, 0], [-2, 0]]
"""OUTSIDE_CHAIR だけが外に出る、敷地の角。"""


class LabeledHouse:
    """写真は 3 枚で、どれも z の向きを正面から見る。左半分は窓、右半分は椅子の切り抜き。"""

    def __init__(self, work_dir: Path):
        self.work_dir = work_dir
        self.version = work_dir / "house" / "v1"
        reference = work_dir / "house" / "reference"
        for folder in (reference / "images", reference / "sparse" / "0"):
            folder.mkdir(parents=True)
        self.positions = reference / "sparse" / "0" / "images.bin"
        self.positions.write_bytes(b"positions")
        self._take_photos(work_dir / "house" / "cameras-1" / "photos")
        self._label_splats()

    def _take_photos(self, folder: Path) -> None:
        for part in ("images", "sparse/0"):
            (folder / part).mkdir(parents=True)
        names = [f"{number:06}" for number in (10, 20, 30)]
        size = (PINHOLE.width, PINHOLE.height)
        poses = {f"{name}.jpg": look_from([0.1 * k, 0, 0]) for k, name in enumerate(names)}
        make_model(poses).write(folder / "sparse" / "0")
        masks = self.version / "sam3" / "abc"
        masks.mkdir(parents=True)
        (self.version / "sam3" / "in_use.txt").write_text("abc", encoding="utf-8")
        painted = np.full(size[::-1], WINDOW, np.uint8)
        painted[:, PINHOLE.width // 2 :] = CHAIR
        for name in names:
            Image.new("RGB", size, (90, 90, 90)).save(folder / "images" / f"{name}.jpg")
            Image.fromarray(painted).save(masks / f"{name}.png")

    def _label_splats(self) -> None:
        chance = np.random.default_rng(0)
        # 撮影位置と同じ、y が下を向く座標
        groups = [
            (WINDOW, chance.uniform([-0.6, -0.1, 2], [-0.5, 0.0, 2.01], (120, 3))),
            (CHAIR, chance.uniform([0.4, 0.1, 2], [0.5, 0.2, 2.01], (140, 3))),
            (CHAIR, chance.uniform([-0.3, 0.1, 2], [-0.2, 0.2, 2.01], (130, 3))),
            (CHAIR, chance.uniform([0.7, 0.1, 2], [0.8, 0.2, 2.01], (110, 3))),
            (GROUND, chance.uniform([-1, 0.7, 1], [1, 0.71, 3], (200, 3))),
        ]
        points = np.concatenate([points for _, points in groups]) * (1, -1, -1)
        labels = np.concatenate([np.full(len(points), label) for label, points in groups])
        splat = self.version / "out" / "splat" / "splat.sog"
        splat.parent.mkdir(parents=True)
        splat.write_bytes(b"abc")
        write_splats(self.version / "web_splats.ply", points)
        numbers, objects = split_objects(
            points, labels, [WINDOW, CHAIR], gap_m=0.04, min_splats=100
        )
        table = LabelTable(
            splat=describe_file(splat),
            splats=len(points),
            labels=[
                NO_LABEL,
                SplatLabel(id=GROUND, name="ground", ja="地面", kind="surface"),
                SplatLabel(id=WINDOW, name="window", ja="窓", kind="object"),
                SplatLabel(id=CHAIR, name="chair", ja="椅子", kind="object"),
            ],
            objects=objects,
            method={"photos": 3, "objects": {"min_splats": 100}},
        )
        (self.version / "labels" / "split").mkdir(parents=True)
        write_labels(self.version / "labels" / "split", LabeledSplats(labels, numbers, table))

    def settings(self, text: str = "") -> ScanSettings:
        path = write_settings(self.work_dir, text)
        return load_settings(path, self.work_dir, STAGES)

    def run(self, text: str = "", rerun_from: str | None = None) -> None:
        run_stages(STAGES, self.settings(text), None, rerun_from)

    def answer_land(self, corners: list[list[float]]) -> None:
        self._answer("land_range", describe_land(self.settings().inputs), {"corners": corners})

    def answer_objects(self, keep: list[int]) -> None:
        """敷地の範囲を決めて流したあとで答える。"""
        table = read_labels(self.version / "labels" / "in_land").table
        self._answer("object_review", list_objects(table), {"keep": keep})

    def _answer(self, point: str, material: BaseModel, answer: dict[str, Any]) -> None:
        mark = mark_material(material)
        save_answer(self.version, point, {"material": mark, "reason": "見て決めた", **answer})
