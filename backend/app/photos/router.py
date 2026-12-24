from fastapi import APIRouter
from fastapi.responses import FileResponse

from app.errors import NOT_FOUND, ErrorMessage
from app.photos.schemas import CameraDetail, ColmapPose, PhotoDetail
from app.photos.viewer_camera import viewer_camera_of
from app.scans.stored_files import find_local_file
from app.viewing.viewable_scans import ViewablePhoto

router = APIRouter()


@router.get("/photos/{photo_id}", operation_id="getPhoto", responses=NOT_FOUND)
def get_photo(photo: ViewablePhoto) -> PhotoDetail:
    """写真 1 枚の、撮った姿勢とカメラ。"""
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
def get_photo_image(photo: ViewablePhoto) -> FileResponse:
    """写真の画像。"""
    # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
    return FileResponse(find_local_file(photo.image_file), headers={"Cache-Control": "no-store"})
