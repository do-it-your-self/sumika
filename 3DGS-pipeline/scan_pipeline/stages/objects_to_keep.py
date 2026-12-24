"""フェーズ 5: 敷地の外の物と、名前の合っていない物を外す。Splat の粒は消さない。"""

import pycolmap
from pydantic import BaseModel, PositiveFloat, PositiveInt, TypeAdapter

from scan_pipeline.decision_points.land_range import LAND_RANGE, LandToDraw
from scan_pipeline.decision_points.object_review import (
    OBJECT_REVIEW,
    ObjectsToReview,
    ObjectToReview,
)
from scan_pipeline.input_contents import describe_contents
from scan_pipeline.locations import ScanInputs
from scan_pipeline.stages.object_labels import SPLIT, list_masks, read_points, read_views
from scan_pipeline.stages.photo_set import PHOTO_SET
from scan_pipeline.workflow.stage import Stage, StageParams, StageWork
from scan_processing.cameras.photo_set import MODEL
from scan_processing.cameras.reference import MODEL as REFERENCE_MODEL
from scan_processing.labels.files import FILES, LabelTable, read_labels, write_labels
from scan_processing.labels.narrowing import keep_inside, keep_objects, measure_area
from scan_processing.labels.object_photos import ObjectPhoto, choose_photos
from scan_processing.splats.web import turn_over

IN_LAND = "labels/in_land"
"""SPLIT から、敷地の外の粒の名前と、物の番号を外した結果。"""
OBJECT_PHOTOS = "object_photos.json"
"""物の番号ごとの、よく写っている写真。"""
LABELS = "out/splat"
"""引き渡す Splat の隣に、IN_LAND から、名前の合っていない物を外した結果を置く。"""
SCENE_PHOTOS = "out/scene/object-photos.json"
"""引き渡す物の、よく写っている写真。"""

PHOTOS_OF_OBJECTS = TypeAdapter(dict[int, list[ObjectPhoto]])


class PhotoParams(StageParams):
    count: PositiveInt = 5
    """物 1 つにつき、何枚まで選ぶか。"""
    depth_m: PositiveFloat = 0.05
    """写真ごとに、一番手前の粒からこの奥行き（m）までの粒を、写っているとみなす。"""


def describe_land(inputs: ScanInputs) -> LandToDraw:
    return LandToDraw(reference=describe_contents(inputs)["reference"][REFERENCE_MODEL])


def _keep_land(work: StageWork[StageParams]) -> str:
    version = work.folders.version
    corners = work.desk.decide(LAND_RANGE, describe_land(work.inputs)).corners
    before = read_labels(version / SPLIT)
    after = before
    summary = "範囲を決めていないので、何も外しませんでした"
    if corners:
        # 物に分けたときと同じ数で、物とみなすかを決める
        min_splats = before.table.method["objects"]["min_splats"]
        after = keep_inside(before, read_points(version), corners, min_splats=min_splats)
        removed = len(before.table.objects) - len(after.table.objects)
        summary = f"敷地（約 {measure_area(corners):.0f} m²）の外にある物 {removed} 個を外しました"
    (version / IN_LAND).mkdir(parents=True)
    write_labels(version / IN_LAND, after)
    return summary


def _link_photos(work: StageWork[PhotoParams]) -> str:
    version = work.folders.version
    model = pycolmap.Reconstruction(work.folders.cameras / PHOTO_SET / MODEL)
    photos = choose_photos(
        turn_over(read_points(version)),
        read_labels(version / IN_LAND),
        read_views(model, list_masks(version, model)),
        depth_m=work.params.depth_m,
        count=work.params.count,
    )
    (version / OBJECT_PHOTOS).write_bytes(PHOTOS_OF_OBJECTS.dump_json(photos, indent=1))
    unseen = sum(not each for each in photos.values())
    summary = f"{len(photos)} 個の物の写真を選びました"
    if unseen:
        summary += f"（{unseen} 個は、どの写真にも写っていません）"
    return summary


def list_objects(table: LabelTable) -> ObjectsToReview:
    names = {label.id: label.name for label in table.labels}
    return ObjectsToReview(
        objects=[
            ObjectToReview(id=each.id, label=names[each.label], splats=each.splats)
            for each in table.objects
        ]
    )


class _PhotosOfObject(BaseModel):
    object: int
    photos: list[dict[str, object]]


class _ScenePart(BaseModel):
    """sumika が読み込む、値のファイルの形。"""

    format: str = "scene-part/1"
    object_photos: list[_PhotosOfObject]


def _keep_right_objects(work: StageWork[StageParams]) -> str:
    version = work.folders.version
    before = read_labels(version / IN_LAND)
    answer = work.desk.decide(OBJECT_REVIEW, list_objects(before.table))
    after = keep_objects(before, answer.keep)
    write_labels(version / LABELS, after)
    photos = PHOTOS_OF_OBJECTS.validate_json((version / OBJECT_PHOTOS).read_bytes(), strict=False)
    part = _ScenePart(
        object_photos=[
            _PhotosOfObject(
                object=each.id,
                photos=[
                    {"rank": rank, **photo.model_dump()}
                    for rank, photo in enumerate(photos[each.id], 1)
                ],
            )
            for each in after.table.objects
        ]
    )
    (version / SCENE_PHOTOS).parent.mkdir(parents=True, exist_ok=True)
    (version / SCENE_PHOTOS).write_text(part.model_dump_json(indent=1), encoding="utf-8")
    return f"{len(before.table.objects)} 個の物のうち、{len(after.table.objects)} 個を残しました"


STAGES = (
    Stage(
        name="land",
        title="敷地の範囲の入力",
        folder="version",
        outputs=(IN_LAND,),
        run=_keep_land,
        params_type=StageParams,
        inputs=("reference",),
        decisions=(LAND_RANGE,),
    ),
    Stage(
        name="link_photos",
        title="物と写真の紐付け",
        folder="version",
        outputs=(OBJECT_PHOTOS,),
        run=_link_photos,
        params_type=PhotoParams,
    ),
    Stage(
        name="object_review",
        title="名前が合っている物の選択",
        folder="version",
        outputs=(*(f"{LABELS}/{name}" for name in FILES), SCENE_PHOTOS),
        run=_keep_right_objects,
        params_type=StageParams,
        decisions=(OBJECT_REVIEW,),
    ),
)
