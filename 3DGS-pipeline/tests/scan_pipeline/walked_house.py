"""テストで使う、物を選び終えた、小さなスキャン。外の地面から、高い家の中へ歩いて入る。"""

from pathlib import Path
from types import SimpleNamespace

import numpy as np
import pycolmap
from PIL import Image

from scan_pipeline.settings import ScanSettings, load_settings
from scan_pipeline.stages import opening_refinement, scene_values
from scan_pipeline.workflow.runner import run_stages
from scan_processing.labels.files import (
    NO_LABEL,
    LabeledSplats,
    LabelTable,
    SplatLabel,
    describe_file,
    write_labels,
)
from scan_processing.labels.objects import describe_object
from scan_processing.scene.scene_part import (
    PhotosOfObject,
    RankedPhoto,
    ScenePart,
    read_part,
    write_part,
)
from tests.camera_models import look_from, make_model
from tests.scan_pipeline.samples import write_settings
from tests.splat_files import write_splats

GROUND, FLOOR, WINDOW, DOOR, CHAIR = 4, 3, 9, 10, 30
GROUND_M, FLOOR_M = -0.2, 0.5
WINDOW_ID, SCRAP_ID, STOOL_ID, LAMP_ID = 1, 2, 4, 5
"""物の番号。3 は、人が選ばなかった物なので無い。"""
OBJECTS = {
    # 幅 1.2 m、高さ 1 m、床から 0.8 m
    WINDOW_ID: (WINDOW, [1.4, 1.3, -1.02], [2.6, 2.3, -0.98]),
    # 幅 10 cm の、ドアの切れ端
    SCRAP_ID: (DOOR, [7, 0.5, -1.02], [7.1, 2.5, -0.98]),
    STOOL_ID: (CHAIR, [1.9, 0.5, -0.8], [2.1, 0.9, -0.6]),
    LAMP_ID: (CHAIR, [3.4, 2, -1], [3.6, 2.2, -0.8]),
}
STAGES = (*scene_values.STAGES, *opening_refinement.STAGES)
TOOLS = SimpleNamespace(segmentation_python="python", sam3_weights=Path("weights"))
PHOTOS = {WINDOW_ID: ("000010.jpg", "000020.jpg"), SCRAP_ID: ("000020.jpg",)}


class WalkedHouse:
    def __init__(self, work_dir: Path):
        self.work_dir = work_dir
        self.version = work_dir / "house" / "v1"
        chance = np.random.default_rng(0)
        ground = chance.uniform([-10, GROUND_M - 0.01, -1], [0, GROUND_M + 0.01, 1], (8000, 3))
        floor = chance.uniform([0, FLOOR_M - 0.01, -1], [10, FLOOR_M + 0.01, 1], (8000, 3))
        self._walk(np.concatenate([ground, floor]))
        self._label_splats(ground, floor, chance)
        self._link_photos()

    def _walk(self, points: np.ndarray) -> None:
        """頭の高さのカメラで、外から家の中まで歩く。撮影位置の座標は、y が下を向く。"""
        path = [
            look_from([x, -1.6 - height, 0])
            for start, height in ((-9.45, GROUND_M), (0.07, FLOOR_M))
            for x in np.arange(start, start + 9.4, 0.07).tolist()
        ]
        self.reference = self.work_dir / "house" / "reference"
        self._write_model(self.reference, path, points)
        self._write_model(self.work_dir / "house" / "cameras-1" / "photos", path[:21], points)

    def _write_model(self, folder: Path, path: list[pycolmap.Rigid3d], points: np.ndarray) -> None:
        model = make_model({f"{number:06}.jpg": pose for number, pose in enumerate(path)})
        for point in points * (1, -1, -1):
            model.add_point3D(point, pycolmap.Track(), np.zeros(3, np.uint8))
        for part in ("images", "sparse/0"):
            (folder / part).mkdir(parents=True)
        model.write(folder / "sparse" / "0")

    def walk_only(self, count: int) -> None:
        """基準のスキャンを、外の地面を count 歩だけ歩いたものに変える。"""
        path = [look_from([-9 + 0.21 * number, -1.6 - GROUND_M, 0]) for number in range(count)]
        make_model({f"{number:06}.jpg": pose for number, pose in enumerate(path)}).write(
            self.reference / "sparse" / "0"
        )

    def _label_splats(
        self, ground: np.ndarray, floor: np.ndarray, chance: np.random.Generator
    ) -> None:
        # 家の中にも、間違って地面の名前の付いた粒が少しある
        wrong = floor[floor[:, 0] > 8][:10]
        groups = [(0, GROUND, ground), (0, GROUND, wrong), (0, FLOOR, floor)]
        groups += [
            (number, label, chance.uniform(low, high, (400, 3)))
            for number, (label, low, high) in OBJECTS.items()
        ]
        points = np.concatenate([group for _, _, group in groups])
        splat = self.version / "out" / "splat" / "splat.sog"
        splat.parent.mkdir(parents=True)
        splat.write_bytes(b"abc")
        write_splats(self.version / "web_splats.ply", points)
        table = LabelTable(
            splat=describe_file(splat),
            splats=len(points),
            labels=[
                NO_LABEL,
                SplatLabel(id=FLOOR, name="floor", ja="床", kind="surface"),
                SplatLabel(id=GROUND, name="ground", ja="地面", kind="surface"),
                SplatLabel(id=WINDOW, name="window", ja="窓", kind="object"),
                SplatLabel(id=DOOR, name="door", ja="ドア", kind="object"),
                SplatLabel(id=CHAIR, name="chair", ja="椅子", kind="object"),
            ],
            objects=[describe_object(number, label, group) for number, label, group in groups[3:]],
            method={},
        )
        labels = np.concatenate([np.full(len(group), label) for _, label, group in groups])
        numbers = np.concatenate([np.full(len(group), number) for number, _, group in groups])
        write_labels(
            splat.parent,
            LabeledSplats(labels.astype(np.uint8), numbers.astype(np.uint16), table),
        )

    def _link_photos(self) -> None:
        for names in PHOTOS.values():
            for name in names:
                path = self.work_dir / "house" / "cameras-1" / "photos" / "images" / name
                Image.new("RGB", (100, 80), (90, 90, 90)).save(path)
        linked = [
            PhotosOfObject(
                object=number,
                photos=[
                    RankedPhoto(
                        photo=name,
                        rank=rank,
                        visible_splats=400,
                        agreeing_splats=400 - rank,
                        box_px=(40, 30, 59, 49),
                        in_frame=True,
                    )
                    for rank, name in enumerate(PHOTOS.get(number, ()), 1)
                ],
            )
            for number in OBJECTS
        ]
        write_part(
            self.version / "out" / "scene" / "object-photos.json", ScenePart(object_photos=linked)
        )

    def settings(self, text: str = "") -> ScanSettings:
        return load_settings(write_settings(self.work_dir, text), self.work_dir, STAGES)

    def run(self, text: str = "", rerun_from: str | None = None) -> None:
        run_stages(STAGES, self.settings(text), TOOLS, rerun_from)

    def read(self, name: str) -> ScenePart:
        return read_part(self.version / "out" / "scene" / f"{name}.json")
