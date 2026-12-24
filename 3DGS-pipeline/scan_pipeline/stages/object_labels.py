"""フェーズ 4: 写真に写った物を切り抜き、Splat の粒に名前を付けて、1 つずつの物に分ける。"""

import hashlib
import json
import shutil
from collections import Counter
from collections.abc import Iterator, Mapping, Sequence
from pathlib import Path

import numpy as np
import pycolmap
from PIL import Image
from pydantic import Field, PositiveFloat, PositiveInt, TypeAdapter

from scan_pipeline.decision_points.label_list import LABEL_LIST, LabelsToSearch
from scan_pipeline.stages.photo_set import PHOTO_SET
from scan_pipeline.stages.splat_training import CHECK_GPU
from scan_pipeline.stages.web_splat import WEB_SPLAT, WEB_SPLATS
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork, always
from scan_processing.cameras.photo_set import IMAGES, MODEL
from scan_processing.images.contact_sheet import make_contact_sheet
from scan_processing.labels.catalog import Label, LabelGroup, LabelKind, NewLabel, read_known_labels
from scan_processing.labels.files import (
    NO_LABEL,
    LabeledSplats,
    LabelTable,
    SplatLabel,
    describe_file,
    read_labels,
    write_labels,
)
from scan_processing.labels.objects import BOX_PERCENTILES, split_objects
from scan_processing.labels.segmentation import segment_photos
from scan_processing.labels.voting import choose_labels, count_votes
from scan_processing.splats.ply import read_splats
from scan_processing.splats.web import turn_over

SAMPLES = "photo_samples.jpg"
"""名前の一覧を決めるために見る、写真の見本。"""
SEARCHED = "searched_labels.json"
"""写真から探す物の名前の一覧。"""
MASKS = "sam3"
"""切り抜きのフォルダー。探す名前などを変えると、中に別のフォルダーを作る。前の切り抜きは消さない。

何も変えずに流し直すときだけ、今の設定の切り抜きを消して、作り直す。
"""
MASKS_IN_USE = "sam3/in_use.txt"
"""今の設定で使う、MASKS の中のフォルダーの名前。"""
NAMED = "labels/named"
"""粒に名前を付けた結果。"""
SPLIT = "labels/split"
"""NAMED を、1 つずつの物に分けた結果。"""

LABELS = TypeAdapter(list[Label])


class LabelListParams(StageParams):
    samples: PositiveInt = 12
    """見本に並べる写真の数。撮った順に、等しい間隔で選ぶ。"""


class SegmentParams(StageParams):
    photo_every: PositiveInt = 2
    """写真の何枚ごとに 1 枚を切り抜くか。"""
    threshold: float = Field(default=0.4, ge=0, le=1)
    """点数がこれを超えた切り抜きだけを使う。"""


class NameParams(StageParams):
    depth_m: PositiveFloat = 0.05
    """写真ごとに、一番手前の粒からこの奥行き（m）までの粒を、写っているとみなす。"""
    min_votes: PositiveInt = 2
    """名前の付いた写真がこれより少ない粒には、名前を付けない。"""
    min_share: float = Field(default=0.25, ge=0, le=1)
    """一番多い名前でも、票に占める割合がこれに届かない粒には、名前を付けない。"""


class SplitParams(StageParams):
    gap_m: PositiveFloat = 0.04
    """同じ名前の粒を、これくらい（m）離れていれば別の物とする。"""
    min_splats: PositiveInt = 300
    """粒がこれより少ないまとまりは、物にしない。"""


def _choose_labels(work: StageWork[LabelListParams]) -> str:
    version = work.folders.version
    photos = _list_photos(work.folders.cameras)
    picked = np.linspace(0, len(photos) - 1, min(work.params.samples, len(photos))).round()
    samples = [photos[int(number)] for number in picked]
    make_contact_sheet(samples, version / SAMPLES)

    known = read_known_labels()
    never = [label for label in known if label.group is LabelGroup.NEVER]
    labels = [label for label in known if label.group is not LabelGroup.NEVER]
    material = LabelsToSearch(
        labels=[_without_number(label) for label in labels],
        fixed=[label.name for label in labels if label.group is LabelGroup.ALWAYS],
        never=[_without_number(label) for label in never],
        photos=[photo.name for photo in samples],
        sheet=SAMPLES,
        folder=version,
    )
    answer = work.desk.decide(LABEL_LIST, material)
    kept = [label for label in labels if label.name not in answer.remove]
    first_id = max(label.id for label in known) + 1
    added = [
        Label(id=number, **label.model_dump()) for number, label in enumerate(answer.add, first_id)
    ]
    searched = [Label(**label.model_dump(exclude={"group"})) for label in kept] + added
    (version / SEARCHED).write_bytes(LABELS.dump_json(searched, indent=1))
    return f"{len(searched)} 個の名前を探します: {answer.reason}"


def _without_number(label: Label) -> NewLabel:
    return NewLabel(**label.model_dump(include={*NewLabel.model_fields}))


def _list_photos(cameras: Path) -> list[Path]:
    """名前はフレームの番号なので、名前の順が、撮った順になる。"""
    return sorted((cameras / PHOTO_SET / IMAGES).iterdir())


def _read_searched(version: Path) -> list[Label]:
    return LABELS.validate_json((version / SEARCHED).read_bytes(), strict=False)


def _segment(work: StageWork[SegmentParams]) -> str:
    version = work.folders.version
    labels = _read_searched(version)
    photos = _list_photos(work.folders.cameras)[:: work.params.photo_every]
    folder = _name_folder(photos, labels, work.params.threshold)
    masks = version / MASKS / folder
    if work.remakes and masks.exists():
        shutil.rmtree(masks)
    masks.mkdir(parents=True, exist_ok=True)
    left = [photo for photo in photos if not _find_mask(masks, photo.name).exists()]
    painted = segment_photos(
        work.tools.segmentation_python,
        work.tools.sam3_weights,
        left,
        labels,
        work.params.threshold,
    )
    for photo, picture in zip(left, painted, strict=True):
        mask = _find_mask(masks, photo.name)
        # 書いている途中で止まったものを、済んだことにしない
        unfinished = mask.with_suffix(".part")
        Image.fromarray(picture).save(unfinished, format="PNG")
        unfinished.replace(mask)
    (version / MASKS_IN_USE).write_text(folder, encoding="utf-8")
    summary = f"写真 {len(photos)} 枚から、{len(labels)} 個の名前の物を切り抜きました"
    if len(left) < len(photos):
        summary += f"（{len(photos) - len(left)} 枚は、前に切り抜いてありました）"
    return summary


def _name_folder(photos: Sequence[Path], labels: Sequence[Label], threshold: float) -> str:
    """切り抜きを左右するものが同じなら同じ、違えば違う名前。"""
    settings = {
        "labels": [label.model_dump(mode="json", exclude={"name", "ja"}) for label in labels],
        "threshold": threshold,
    }
    contents = hashlib.sha256(json.dumps(settings).encode())
    for photo in photos:
        contents.update(photo.name.encode())
        contents.update(photo.read_bytes())
    return contents.hexdigest()[:12]


def _find_mask(masks: Path, photo_name: str) -> Path:
    return (masks / photo_name).with_suffix(".png")


def _name_splats(work: StageWork[NameParams]) -> str:
    version = work.folders.version
    labels = _read_searched(version)
    ids = [label.id for label in labels]
    model = pycolmap.Reconstruction(work.folders.cameras / PHOTO_SET / MODEL)
    masks = list_masks(version, model)
    votes = count_votes(
        turn_over(read_points(version)),
        read_views(model, masks),
        ids,
        depth_m=work.params.depth_m,
    )
    chosen = choose_labels(
        votes, ids, min_votes=work.params.min_votes, min_share=work.params.min_share
    )
    table = LabelTable(
        splat=describe_file(version / WEB_SPLAT),
        splats=len(chosen),
        labels=[
            NO_LABEL,
            *(
                SplatLabel(**label.model_dump(include={*SplatLabel.model_fields}))
                for label in labels
            ),
        ],
        objects=[],
        method={"photos": len(masks), **work.params.model_dump()},
    )
    (version / NAMED).mkdir(parents=True)
    write_labels(version / NAMED, LabeledSplats(chosen, np.zeros(len(chosen), np.uint16), table))
    share = np.count_nonzero(chosen) / len(chosen)
    return f"写真 {len(masks)} 枚の切り抜きから、粒の {share:.1%} に名前が付きました"


def list_masks(version: Path, model: pycolmap.Reconstruction) -> dict[str, Path]:
    """今の設定で切り抜いた写真の名前ごとの、切り抜きのファイル。"""
    folder = version / MASKS / (version / MASKS_IN_USE).read_text(encoding="utf-8")
    masks = {image.name: _find_mask(folder, image.name) for image in model.images.values()}
    return {name: mask for name, mask in masks.items() if mask.exists()}


def read_views(
    model: pycolmap.Reconstruction, masks: Mapping[str, Path]
) -> Iterator[tuple[pycolmap.Image, pycolmap.Camera, np.ndarray]]:
    """写真と、カメラと、画素ごとの名前の番号。"""
    for name, path in masks.items():
        image = model.find_image_with_name(name)
        with Image.open(path) as mask:
            yield image, model.camera(image.camera_id), np.asarray(mask)


def read_points(version: Path) -> np.ndarray:
    """粒の位置。ブラウザーの座標。"""
    splats = read_splats(version / WEB_SPLATS)
    return np.stack([splats[axis] for axis in "xyz"], axis=1)


def _split_objects(work: StageWork[SplitParams]) -> str:
    version = work.folders.version
    named = read_labels(version / NAMED)
    names = {label.id: label for label in named.table.labels}
    numbers, objects = split_objects(
        read_points(version),
        named.labels,
        [label.id for label in names.values() if label.kind == LabelKind.OBJECT],
        gap_m=work.params.gap_m,
        min_splats=work.params.min_splats,
    )
    method = {
        **named.table.method,
        "objects": {**work.params.model_dump(), "box_percentiles": BOX_PERCENTILES},
    }
    table = named.table.model_copy(update={"objects": objects, "method": method})
    (version / SPLIT).mkdir(parents=True)
    write_labels(version / SPLIT, LabeledSplats(named.labels, numbers, table))
    counts = Counter(names[each.label].ja for each in objects)
    most = "、".join(f"{name} {count}" for name, count in counts.most_common(5))
    return f"{len(objects)} 個の物に分かれました（多い順に {most}）"


STAGES = (
    Stage(
        name="label_list",
        title="物の名前の一覧の決定",
        folder="version",
        outputs=(SAMPLES, SEARCHED),
        run=_choose_labels,
        params_type=LabelListParams,
        decisions=(LABEL_LIST,),
    ),
    Stage(
        name="sam3",
        title="写真の切り抜き",
        folder="version",
        outputs=(MASKS_IN_USE,),
        run=_segment,
        params_type=SegmentParams,
        tools=("segmentation_python", "sam3_weights"),
        if_program_fails=CHECK_GPU,
        uses_gpu=always,
    ),
    Stage(
        name="label_vote",
        title="ガウス点への名前の割り当て",
        folder="version",
        outputs=(NAMED,),
        run=_name_splats,
        params_type=NameParams,
    ),
    Stage(
        name="objects",
        title="物への分割",
        folder="version",
        outputs=(SPLIT,),
        run=_split_objects,
        params_type=SplitParams,
    ),
)
