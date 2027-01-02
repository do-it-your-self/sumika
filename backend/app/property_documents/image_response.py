"""資料に添えたファイルを、画像にして返す。"""

from collections.abc import Callable
from typing import Any

from fastapi import HTTPException, Response

from app.document_reading.page_images import UnreadableFileError, render_page
from app.errors import ErrorMessage
from app.property_documents.models import PropertyDocumentFile
from app.property_documents.thumbnails import THUMBNAIL_SIDE, read_thumbnail
from app.uploads.storage import LocalFolder, S3Bucket

IMAGE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}},
    415: {"model": ErrorMessage, "description": "ファイルが壊れていて、画像にできない"},
    501: {"model": ErrorMessage, "description": "ファイルが、ほかの保存先にある"},
}


def respond_with_image(
    storage: LocalFolder | S3Bucket, file: PropertyDocumentFile, page_number: int = 1
) -> Response:
    def render() -> bytes:
        return render_page(storage.read(file.path), file.content_type, page_number).jpeg

    return _respond(storage, file, render)


def respond_with_thumbnail(
    storage: LocalFolder | S3Bucket, file: PropertyDocumentFile, page_number: int = 1
) -> Response:
    def make() -> bytes:
        if page_number == 1:
            return read_thumbnail(storage, file.path, file.content_type)
        # 置いておく小さい絵は 1 ページ目だけなので、ほかのページは、見るたびに作る
        content = storage.read(file.path)
        return render_page(content, file.content_type, page_number, THUMBNAIL_SIDE).jpeg

    return _respond(storage, file, make)


def _respond(
    storage: LocalFolder | S3Bucket, file: PropertyDocumentFile, make_jpeg: Callable[[], bytes]
) -> Response:
    if file.storage_root.location != storage.location:
        raise HTTPException(501, "このファイルは、ほかの保存先にあるので返せません")
    try:
        jpeg = make_jpeg()
    except UnreadableFileError as error:
        raise HTTPException(415, "ファイルが壊れていて、開けません") from error
    # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
    return Response(jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
