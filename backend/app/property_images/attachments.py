"""物件に画像を足す、消す。画像は保存先に、場所は DB に入れる。"""

from io import BytesIO
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.document_reading.page_images import PDF, UnreadableFileError, render_page
from app.properties.models import Property, PropertyImage
from app.property_documents.thumbnails import thumbnail_path
from app.uploads.content_types import detect_content_type
from app.uploads.document_paths import property_image_path
from app.uploads.storage import LocalFolder, S3Bucket
from app.uploads.storage_roots import ensure_storage_root

# 画面でも、送る前に同じ大きさと数で断る（frontend/src/property-images/choose-images.ts）
MAX_IMAGE_BYTES = 20 * 1024 * 1024
MAX_IMAGES = 20
# 一番長い辺の長さ（画素）。パソコンの画面いっぱいに出しても、ぼやけない大きさ
IMAGE_SIDE = 2560
IMAGE_TYPE = "image/jpeg"


def add_image(
    session: Session, storage: LocalFolder | S3Bucket, chosen: Property, file: UploadFile
) -> None:
    """縮めた画像だけを残す。元の画像には、撮った場所などの情報が入っていることがある。"""
    jpeg = _shrink(file)
    property_id = chosen.id
    path = property_image_path(property_id, uuid4().hex)
    # 送るのに時間がかかることがある。その間、DB の接続をほかのリクエストに返しておく
    session.commit()
    storage.save(path, BytesIO(jpeg), IMAGE_TYPE)
    try:
        ensure_storage_root(session, storage)
        _refuse_too_many(session, property_id)
        session.add(PropertyImage(property_id=property_id, path=path, root=storage.location))
        session.commit()
    except Exception:
        storage.delete(path)
        raise


def delete_image(session: Session, storage: LocalFolder | S3Bucket, image: PropertyImage) -> None:
    root, path = image.root, image.path
    session.delete(image)
    session.commit()
    # ブランチの DB は main の DB のコピーなので、main の画像を指す行もある。それは消さない
    if root == storage.location:
        storage.delete(path)
        storage.delete(thumbnail_path(path))


def _shrink(file: UploadFile) -> bytes:
    if file.size > MAX_IMAGE_BYTES:
        raise HTTPException(413, "画像は、1 枚 20 MB までにしてください")
    content_type = detect_content_type(file.file)
    if content_type is None or content_type == PDF:
        raise HTTPException(415, "選べるのは、画像（JPEG、PNG、WebP）だけです")
    try:
        return render_page(file.file.read(), content_type, 1, IMAGE_SIDE).jpeg
    except UnreadableFileError as error:
        raise HTTPException(415, "画像が壊れていて、開けません") from error


def _refuse_too_many(session: Session, property_id: int) -> None:
    """同時に足しても上限を超えないように、物件に鍵をかけてから数える。"""
    session.execute(select(Property.id).where(Property.id == property_id).with_for_update())
    count = session.scalar(
        select(func.count())
        .select_from(PropertyImage)
        .where(PropertyImage.property_id == property_id)
    )
    if count >= MAX_IMAGES:
        raise HTTPException(409, f"画像は、{MAX_IMAGES} 枚までです")
