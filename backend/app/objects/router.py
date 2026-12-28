from fastapi import APIRouter
from sqlalchemy import select
from sqlalchemy.orm import contains_eager, joinedload

from app.database import DatabaseSession
from app.errors import NOT_FOUND
from app.objects.details import describe_object
from app.objects.models import Label, ObjectPhoto, SceneObject
from app.objects.pointed_object import find_pointed_object
from app.objects.schemas import (
    ObjectDetail,
    ObjectPhotoDetail,
    ObjectSummary,
    PointedPlace,
    SplatNumbersLocation,
)
from app.objects.splats import find_splats_of, get_objects_file
from app.photos.models import Photo
from app.photos.viewer_camera import viewer_camera_of
from app.scans.stored_files import ScanStorage, find_scan_file_url
from app.viewing.viewable_scans import ViewableObject, ViewableScan

router = APIRouter()


@router.get("/scans/{key}/objects", operation_id="listScanObjects", responses=NOT_FOUND)
def list_scan_objects(
    scan: ViewableScan, session: DatabaseSession, label: str | None = None
) -> list[ObjectSummary]:
    """スキャンの物の一覧。label に英語名（window など）を渡すと、その名前の物だけを返す。"""
    query = (
        select(SceneObject)
        .join(SceneObject.label)
        .options(contains_eager(SceneObject.label), joinedload(SceneObject.opening))
        .where(SceneObject.scan_id == scan.id)
        .order_by(SceneObject.local_id)
    )
    if label is not None:
        query = query.where(Label.name == label)
    return [ObjectSummary.model_validate(row) for row in session.scalars(query)]


@router.post("/scans/{key}/pointed-object", operation_id="findPointedObject", responses=NOT_FOUND)
def get_pointed_object(
    scan: ViewableScan, place: PointedPlace, session: DatabaseSession, storage: ScanStorage
) -> ObjectSummary | None:
    """ペンで指した物。壁や床など、物でない所なら null。メモを残すときも、同じ決め方をする。"""
    found, _ = find_pointed_object(
        session, storage, scan.id, place.seen_from, place.surface, place.splats
    )
    if found is None:
        return None
    return ObjectSummary.model_validate(found)


@router.get("/objects/{object_id}", operation_id="getObject", responses=NOT_FOUND)
def get_object(chosen: ViewableObject, session: DatabaseSession) -> ObjectDetail:
    """物 1 つと、採用中の値、一番よく写っている写真とそのカメラ。"""
    return describe_object(session, chosen)


@router.get(
    "/objects/{object_id}/splats",
    operation_id="listObjectSplats",
    responses=NOT_FOUND,
)
def list_object_splats(
    chosen: ViewableObject, session: DatabaseSession, storage: ScanStorage
) -> list[int]:
    """物を作っている粒の番号。家の Splat の中での並び順で、0 から数える。"""
    return find_splats_of(session, storage, chosen)


@router.get(
    "/objects/{object_id}/splat-numbers-location",
    operation_id="getObjectSplatNumbersLocation",
    responses=NOT_FOUND,
)
def get_object_splat_numbers_location(
    chosen: ViewableObject, session: DatabaseSession, storage: ScanStorage
) -> SplatNumbersLocation:
    """物を作っている粒を、画面が自分で探すときに読むファイル。"""
    return SplatNumbersLocation(
        url=find_scan_file_url(storage, get_objects_file(session, chosen)),
        object_number=chosen.local_id,
    )


@router.get("/objects/{object_id}/photos", operation_id="listObjectPhotos", responses=NOT_FOUND)
def list_object_photos(chosen: ViewableObject, session: DatabaseSession) -> list[ObjectPhotoDetail]:
    """物が写っている写真を、よく写っている順に返す。"""
    query = (
        select(ObjectPhoto)
        .options(
            joinedload(ObjectPhoto.photo).options(joinedload(Photo.scan), joinedload(Photo.camera))
        )
        .where(ObjectPhoto.object_id == chosen.id)
        .order_by(ObjectPhoto.rank)
    )
    return [
        ObjectPhotoDetail(
            photo_id=row.photo_id,
            rank=row.rank,
            visible_splats=row.visible_splats,
            agreeing_splats=row.agreeing_splats,
            box_px=row.box_px,
            in_frame=row.in_frame,
            viewer_camera=viewer_camera_of(row.photo),
        )
        for row in session.scalars(query)
    ]
