"""資料に添えたファイルを、画像にして返す。"""

from typing import Any

from fastapi import HTTPException, Response

from app.document_reading.page_images import UnreadableFileError, render_page
from app.errors import ErrorMessage
from app.property_documents.models import PropertyDocumentFile
from app.uploads.storage import LocalFolder, S3Bucket

IMAGE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"content": {"image/jpeg": {"schema": {"type": "string", "format": "binary"}}}},
    415: {"model": ErrorMessage, "description": "ファイルが壊れていて、画像にできない"},
    501: {"model": ErrorMessage, "description": "ファイルが、ほかの保存先にある"},
}


def respond_with_image(
    storage: LocalFolder | S3Bucket, file: PropertyDocumentFile, page_number: int = 1
) -> Response:
    if file.storage_root.location != storage.location:
        raise HTTPException(501, "このファイルは、ほかの保存先にあるので返せません")
    try:
        image = render_page(storage.read(file.path), file.content_type, page_number)
    except UnreadableFileError as error:
        raise HTTPException(415, "ファイルが壊れていて、開けません") from error
    # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
    return Response(image.jpeg, media_type="image/jpeg", headers={"Cache-Control": "no-store"})
