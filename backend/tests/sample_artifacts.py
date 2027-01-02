"""テスト用の成果物。実在しない家に、床の段、窓、ドア、木が 1 つずつある。"""

import hashlib
import json
import struct
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SCAN_KEY = "sample-scan"
PHOTOS = "scans/house-900/2026-01-01/photos-1"
VERSION = "scans/house-900/2026-01-01/sample"

OPENINGS = [
    {"type": "opening", "ref": "opening:1", "object": "object:1", "kind": "window"},
    {"type": "opening", "ref": "opening:2", "object": "object:2", "kind": "door"},
]


@dataclass(frozen=True)
class SampleArtifacts:
    """成果物を書いたフォルダー。data_dir が、data/ にあたる。"""

    data_dir: Path

    @property
    def manifest(self) -> Path:
        return self.scene("manifest.json")

    @property
    def splat(self) -> Path:
        return self.data_dir / VERSION / "splat" / "sample.sog"

    def photo(self, name: str) -> Path:
        return self.data_dir / PHOTOS / "images" / name

    def scene(self, name: str) -> Path:
        return self.data_dir / VERSION / "scene" / name


def write_sample_artifacts(data_dir: Path) -> SampleArtifacts:
    artifacts = SampleArtifacts(data_dir)
    _write_photos(data_dir / PHOTOS)
    _write_splat(artifacts.splat)
    _write_scene(artifacts)
    return artifacts


@contextmanager
def edit_json(path: Path) -> Iterator[dict[str, Any]]:
    """JSON の中身を渡し、テストが変えたものを書き戻す。"""
    content = json.loads(path.read_text(encoding="utf-8"))
    yield content
    _write_json(path, content)


def part_fact(subject: str, key: str, value: Any, **fields: Any) -> dict[str, Any]:
    """値のファイルの値 1 つ。出どころや状態を変えるときは、fields で渡す。"""
    defaults = {"source": "measured_3dgs", "method": {"tool": "sample"}}
    return {"subject": subject, "key": key, "value": value} | defaults | fields


def pack_cameras(*cameras: tuple[int, int, int, int, list[float]]) -> bytes:
    """cameras.bin の中身。カメラは、番号、モデル、幅、高さ、焦点距離や画像の中心の順。"""
    packed = struct.pack("<Q", len(cameras))
    for camera_id, model, width, height, params in cameras:
        packed += struct.pack("<IiQQ", camera_id, model, width, height)
        packed += struct.pack(f"<{len(params)}d", *params)
    return packed


def pack_images(*images: tuple[str, int, list[float], int]) -> bytes:
    """images.bin の中身。写真は、名前、カメラの番号、姿勢、写真の中の点の数の順。"""
    packed = struct.pack("<Q", len(images))
    for image_id, (name, camera_id, pose, point_count) in enumerate(images, 1):
        packed += struct.pack("<I7dI", image_id, *pose, camera_id)
        packed += name.encode() + b"\0"
        packed += struct.pack("<Q", point_count)
        packed += struct.pack("<2dq", 1.0, 2.0, -1) * point_count
    return packed


def _write_json(path: Path, content: dict[str, Any]) -> None:
    path.write_text(json.dumps(content, ensure_ascii=False), encoding="utf-8")


def _write_photos(folder: Path) -> None:
    """写真 2 枚と、2 台のカメラ。2 台目のカメラは、どの写真も使っていない。"""
    images = folder / "images"
    images.mkdir(parents=True)
    for name in ("000010.jpg", "000020.jpg"):
        (images / name).write_bytes(name.encode())
    (folder / "frames.csv").write_text(
        "frame,time_s,blur\n10,0.5,0.25\n20,1.0,0.75\n30,1.5,0.5\n", encoding="utf-8"
    )
    model = folder / "sparse" / "0"
    model.mkdir(parents=True)
    (model / "cameras.bin").write_bytes(
        pack_cameras(
            (1, 1, 400, 200, [100.0, 110.0, 200.0, 100.0]),
            (2, 1, 300, 200, [90.0, 90.0, 150.0, 100.0]),
        )
    )
    (model / "images.bin").write_bytes(
        pack_images(
            ("000010.jpg", 1, [1.0, 0.0, 0.0, 0.0, 0.0, 0.0, 0.0], 3),
            ("000020.jpg", 1, [0.1, 0.5, 0.7, -0.5, 1.0, 2.0, 3.0], 0),
        )
    )
    (model / "points3D.bin").write_bytes(struct.pack("<Q", 0))


def _write_splat(splat: Path) -> None:
    """粒は 6 個。窓、ドア、木に 2 つずつある。"""
    splat.parent.mkdir(parents=True)
    splat.write_bytes(b"sample splat")
    splat.with_name("splat-labels.bin").write_bytes(bytes([1, 1, 2, 2, 3, 3]))
    splat.with_name("splat-labels-objects.bin").write_bytes(struct.pack("<6H", 1, 1, 2, 2, 3, 3))
    names = [("unknown", "不明"), ("window", "窓"), ("door", "ドア"), ("tree", "木")]
    _write_json(
        splat.with_name("splat-labels.json"),
        {
            "splat": {"sha256": hashlib.sha256(splat.read_bytes()).hexdigest()},
            "splats": 6,
            "labels": [
                {"id": number, "name": name, "ja": ja, "kind": "object"}
                for number, (name, ja) in enumerate(names)
            ],
            "objects": [
                {
                    "id": number,
                    "label": number,
                    "splats": 2,
                    "box": {"min": [number, 0.0, 0.0], "max": [number + 1.0, 1.0, 1.0]},
                }
                for number in (1, 2, 3)
            ],
            "method": {"photos": 2},
        },
    )


def _write_scene(artifacts: SampleArtifacts) -> None:
    artifacts.manifest.parent.mkdir(parents=True)
    parts = {
        "levels.json": {
            "entities": [{"type": "scan", "ref": "scan"}, {"type": "level", "ref": "level:1"}],
            "relations": [
                {
                    "ref": f"rel:on_level:{number}",
                    "kind": "on_level",
                    "subject": f"object:{number}",
                    "target": "level:1",
                }
                for number in (1, 2, 3)
            ],
            "facts": [
                part_fact("scan", "frame.meters_per_unit", 1.0, unit="m"),
                part_fact("level:1", "level.height_m", 0.0, unit="m"),
            ],
        },
        "openings.json": {
            "entities": OPENINGS,
            "relations": [
                {
                    "ref": "rel:near:1:3",
                    "kind": "near",
                    "subject": "opening:1",
                    "target": "object:3",
                }
            ],
            "facts": [
                part_fact(
                    "opening:1",
                    "opening.bottom_y_m",
                    2.0,
                    unit="m",
                    frame="sample",
                    uncertainty={"plus_minus": 0.5},
                    evidence=[{"type": "photo", "name": "000010.jpg"}],
                ),
                part_fact("opening:2", "opening.bottom_y_m", 1.0, unit="m", status="candidate"),
                # 長さは、値のファイルにあっても DB に入れない
                part_fact("opening:1", "opening.width_m", 2.0, unit="m"),
                part_fact("rel:near:1:3", "relation.distance_m", 4.0, unit="m"),
            ],
        },
        # 窓は 2 番目の写真に一番よく写っているが、代表には 1 番目の写真を選んである
        "object-photos.json": {
            "entities": [{"type": "object", "ref": f"object:{number}"} for number in (1, 2, 3)],
            "object_photos": [
                {"object": 1, "photos": [_seen("000020.jpg", 1), _seen("000010.jpg", 2)]},
                {"object": 2, "photos": [_seen("000020.jpg", 1), _seen("000010.jpg", 2)]},
            ],
        },
        "judgements.json": {
            "entities": OPENINGS,
            "facts": [
                part_fact("opening:1", "opening.confirmed", "opening"),
                part_fact("opening:2", "opening.confirmed", "not_opening"),
                part_fact("object:1", "object.thumbnail_photo", "000010.jpg"),
            ],
        },
    }
    for name, part in parts.items():
        _write_json(artifacts.scene(name), {"format": "scene-part/1"} | part)
    _write_json(
        artifacts.manifest,
        {
            "format": "scene-bundle/1",
            "scan": {
                "key": SCAN_KEY,
                "room_key": None,
                "name": "見本の家",
                "frame": "sample",
                "units": "m",
                "colmap_to_viewer": [[1, 0, 0, 0], [0, -1, 0, 0], [0, 0, -1, 0], [0, 0, 0, 1]],
            },
            "files": {
                "web_splat": {"root": "data", "path": f"{VERSION}/splat/sample.sog"},
                "splat_labels": {"root": "data", "path": f"{VERSION}/splat/splat-labels"},
                "colmap_model": {"root": "data", "path": f"{PHOTOS}/sparse/0"},
                "photos_dir": {"root": "data", "path": f"{PHOTOS}/images"},
                "frames_csv": {"root": "data", "path": f"{PHOTOS}/frames.csv"},
            },
            "parts": list(parts),
        },
    )


def _seen(photo: str, rank: int) -> dict[str, Any]:
    return {
        "photo": photo,
        "rank": rank,
        "visible_splats": 10,
        "agreeing_splats": 9,
        "box_px": [rank, 20, 30, 40],
        "in_frame": True,
    }
