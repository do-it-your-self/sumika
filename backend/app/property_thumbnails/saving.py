"""物件のサムネイルを選ぶ、外す。画像は保存先に、場所は DB に入れる。"""

from io import BytesIO
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.document_reading.page_images import PDF, UnreadableFileError, render_page
from app.properties.models import Property, PropertyThumbnail
from app.uploads.content_types import detect_content_type
from app.uploads.storage import LocalFolder, S3Bucket
from app.uploads.storage_roots import ensure_storage_root

# 画面でも、送る前に同じ大きさで断る（frontend/src/properties/choose-thumbnail.ts）
MAX_IMAGE_BYTES = 20 * 1024 * 1024
# 一番長い辺の長さ（画素）。縦長の画像を、横に長いカードいっぱいに広げても、ぼやけない大きさ
THUMBNAIL_SIDE = 1280
THUMBNAIL_TYPE = "image/jpeg"


def replace_thumbnail(
    session: Session, storage: LocalFolder | S3Bucket, chosen: Property, file: UploadFile
) -> None:
    """縮めた画像だけを残す。元の画像には、撮った場所などの情報が入っていることがある。"""
    jpeg = _shrink(file)
    property_id = chosen.id
    path = f"property-thumbnails/{property_id}/{uuid4().hex}"
    # 送るのに時間がかかることがある。その間、DB の接続をほかのリクエストに返しておく
    session.commit()
    storage.save(path, BytesIO(jpeg), THUMBNAIL_TYPE)
    try:
        ensure_storage_root(session, storage)
        replaced = _delete_row(session, property_id)
        session.add(PropertyThumbnail(property_id=property_id, path=path, root=storage.location))
        session.commit()
    except Exception:
        storage.delete(path)
        raise
    _delete_content(storage, replaced)


def remove_thumbnail(session: Session, storage: LocalFolder | S3Bucket, chosen: Property) -> None:
    removed = _delete_row(session, chosen.id)
    session.commit()
    _delete_content(storage, removed)


def _shrink(file: UploadFile) -> bytes:
    if file.size > MAX_IMAGE_BYTES:
        raise HTTPException(413, "画像は、20 MB までにしてください")
    content_type = detect_content_type(file.file)
    if content_type is None or content_type == PDF:
        raise HTTPException(415, "選べるのは、画像（JPEG、PNG、WebP）だけです")
    try:
        return render_page(file.file.read(), content_type, 1, THUMBNAIL_SIDE).jpeg
    except UnreadableFileError as error:
        raise HTTPException(415, "画像が壊れていて、開けません") from error


def _delete_row(session: Session, property_id: int) -> tuple[str, str] | None:
    """消した行の、保存先と場所。同時に差し替えても行が 2 つにならないように、物件に鍵をかける。"""
    session.execute(select(Property.id).where(Property.id == property_id).with_for_update())
    row = session.scalar(
        select(PropertyThumbnail).where(PropertyThumbnail.property_id == property_id)
    )
    if row is None:
        return None
    session.delete(row)
    session.flush()
    return row.root, row.path


def _delete_content(storage: LocalFolder | S3Bucket, deleted: tuple[str, str] | None) -> None:
    if deleted is None:
        return
    root, path = deleted
    # ブランチの DB は main の DB のコピーなので、main の画像を指す行もある。それは消さない
    if root == storage.location:
        storage.delete(path)
