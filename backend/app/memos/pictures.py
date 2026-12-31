"""メモの画像を返す。書いた人にも、引用された問い合わせを読む会社にも使う。"""

from typing import Literal
from uuid import UUID

from fastapi import HTTPException, Response

from app.memos.models import Memo
from app.memos.writing import PICTURE_TYPE
from app.uploads.storage import LocalFolder, S3Bucket

PICTURE_RESPONSES = {
    200: {"content": {PICTURE_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
}


def send_edited_picture(
    memo: Memo, version: Literal["original", "edited"], storage: LocalFolder | S3Bucket
) -> Response:
    path = memo.edited_picture_path
    if version == "original":
        path = memo.original_picture_path
    if path is None:
        raise HTTPException(404, "このメモには、AI で変えた画像がありません")
    return send_picture(memo, path, storage)


def send_note_image(memo: Memo, image_id: UUID, storage: LocalFolder | S3Bucket) -> Response:
    for image in memo.images:
        if image["id"] == str(image_id):
            return send_picture(memo, image["path"], storage)
    raise HTTPException(404, "画像が見つかりません")


def send_picture(memo: Memo, path: str, storage: LocalFolder | S3Bucket) -> Response:
    if memo.root != storage.location:
        raise HTTPException(404, "画像が、今の保存先にありません")
    return Response(
        storage.read(path),
        media_type=PICTURE_TYPE,
        # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
        headers={"Cache-Control": "no-store"},
    )
