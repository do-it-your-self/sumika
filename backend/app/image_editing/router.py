from collections.abc import AsyncIterator
from dataclasses import dataclass
from io import BytesIO
from typing import Annotated

import httpx2
from fastapi import APIRouter, Depends, HTTPException
from fastapi.sse import EventSourceResponse
from PIL import Image

from app.errors import NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.image_editing.openai_images import edit_image, get_openai_client
from app.image_editing.schemas import ImageEditEvent, ImageEditRequest
from app.viewing.viewable_properties import find_viewable_property
from app.viewing.viewer import find_viewer

router = APIRouter()

# 画面の画像と、囲んだ線の画像が入る大きさ
MAX_EDIT_BYTES = 6_000_000


@dataclass(frozen=True)
class CheckedEdit:
    wanted: ImageEditRequest
    size: tuple[int, int]


def check_edit(wanted: ImageEditRequest) -> CheckedEdit:
    """画像の種類と大きさを、OpenAI に送る前に確かめる。"""
    size = _size_of(wanted.picture, "JPEG", "画面の画像は、JPEG の画像にしてください")
    if wanted.markup is not None:
        markup_size = _size_of(wanted.markup, "PNG", "囲んだ線の画像は、PNG の画像にしてください")
        if markup_size != size:
            raise HTTPException(422, "囲んだ線の画像は、画面の画像と同じ大きさにしてください")
    return CheckedEdit(wanted, size)


def _size_of(content: bytes, format: str, refusal: str) -> tuple[int, int]:
    try:
        with Image.open(BytesIO(content), formats=[format]) as image:
            return image.size
    except (OSError, Image.DecompressionBombError):
        raise HTTPException(415, refusal) from None


@router.post(
    "/properties/{property_id}/image-edits",
    operation_id="editHouseImage",
    max_body_size=MAX_EDIT_BYTES,
    # 画像を作るには費用がかかるので、ログインした人と、内見用の URL から開いた人だけが使える
    dependencies=[Depends(find_viewer), Depends(find_viewable_property)],
    response_class=EventSourceResponse,
    responses={
        **UNAUTHORIZED,
        **NOT_FOUND,
        413: {"model": ErrorMessage, "description": "画像が大きすぎる"},
        415: {"model": ErrorMessage, "description": "画像の種類が違う"},
        503: {"model": ErrorMessage, "description": "画像を作る API キーが設定されていない"},
    },
)
async def edit_house_image(
    checked: Annotated[CheckedEdit, Depends(check_edit)],
    client: Annotated[httpx2.AsyncClient, Depends(get_openai_client)],
) -> AsyncIterator[ImageEditEvent]:
    """家の画面の画像を、指示のとおりに変えた画像を作る。

    作り終わるまで 2 分ほどかかることがある。その間も接続が切れないように、SSE で返す。
    """
    yield await edit_image(client, checked.wanted, checked.size)
