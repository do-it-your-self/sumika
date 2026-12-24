from pathlib import Path

from fastapi import APIRouter, HTTPException
from fastapi.responses import FileResponse

from app.database import DatabaseSession
from app.errors import NOT_FOUND, ErrorMessage, get_or_404
from app.photos.models import Photo
from app.photos.schemas import CameraDetail, ColmapPose, PhotoDetail
from app.photos.viewer_camera import viewer_camera_of

router = APIRouter()


@router.get("/photos/{photo_id}", operation_id="getPhoto", responses=NOT_FOUND)
def get_photo(photo_id: int, session: DatabaseSession) -> PhotoDetail:
    """写真 1 枚の、撮った姿勢とカメラ。"""
    photo = get_or_404(session, Photo, photo_id)
    return PhotoDetail(
        id=photo.id,
        scan_id=photo.scan_id,
        entity_id=photo.entity_id,
        name=photo.name,
        kind=photo.kind,
        used_for_training=photo.used_for_training,
        frame_index=photo.frame_index,
        time_s=photo.time_s,
        blur=photo.blur,
        colmap_pose=ColmapPose.model_validate(photo),
        camera=CameraDetail.model_validate(photo.camera),
        viewer_camera=viewer_camera_of(photo),
    )


@router.get(
    "/photos/{photo_id}/image",
    operation_id="getPhotoImage",
    response_class=FileResponse,
    responses={
        **NOT_FOUND,
        200: {"content": {"image/*": {"schema": {"type": "string", "format": "binary"}}}},
        501: {"model": ErrorMessage, "description": "保存先がこのパソコンの外にある"},
    },
)
def get_photo_image(photo_id: int, session: DatabaseSession) -> FileResponse:
    """写真の画像。"""
    photo = get_or_404(session, Photo, photo_id)
    root = photo.image_file.storage_root
    if root.storage != "local":
        raise HTTPException(501, f"保存先が {root.storage} の画像は、まだ返せません")
    path = Path(root.location) / photo.image_file.path
    if not path.is_file():
        raise HTTPException(404, f"{photo.name} の画像が保存先にありません")
    # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
    return FileResponse(path, headers={"Cache-Control": "no-store"})
