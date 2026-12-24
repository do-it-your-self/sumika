"""資料にファイルを添える、外す。中身は保存先に、場所は DB に入れる。"""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.scans.models import StorageRoot
from app.uploads.content_types import detect_content_type
from app.uploads.storage import LocalFolder, S3Bucket

# 画面でも、送る前に同じ大きさで断る（frontend/src/property-documents/choose-files.ts）
MAX_FILE_BYTES = 30 * 1024 * 1024


def attach_file(
    session: Session, storage: LocalFolder | S3Bucket, document: PropertyDocument, file: UploadFile
) -> PropertyDocumentFile:
    if file.size > MAX_FILE_BYTES:
        raise HTTPException(413, "ファイルは、1 つ 30 MB までにしてください")
    content_type = detect_content_type(file.file)
    if content_type is None:
        raise HTTPException(415, "添えられるのは、PDF と画像（JPEG、PNG、WebP）だけです")

    # 元の名前には、パスに使えない文字や、同じ名前のものがある
    path = f"properties/{document.property_id}/{uuid4().hex}"
    # 大きいファイルは送るのに時間がかかる。その間、DB の接続をほかのリクエストに返しておく
    session.commit()
    storage.save(path, file.file, content_type)
    try:
        _ensure_storage_root(session, storage)
        attached = PropertyDocumentFile(
            original_name=file.filename,
            content_type=content_type,
            bytes=file.size,
            path=path,
            root=storage.location,
            position=max((other.position for other in document.files), default=0) + 1,
            uploaded_at=datetime.now(UTC),
        )
        document.files.append(attached)
        session.commit()
    except Exception:
        storage.delete(path)
        raise
    return attached


def _ensure_storage_root(session: Session, storage: LocalFolder | S3Bucket) -> None:
    """置き場所ごとに 1 行。途中で S3 に切り替えても、前のファイルの場所が分かる。"""
    root = {"name": storage.location, "storage": storage.kind, "location": storage.location}
    session.execute(insert(StorageRoot).values(root).on_conflict_do_nothing())


def delete_content(storage: LocalFolder | S3Bucket, file: PropertyDocumentFile) -> None:
    """ファイルの中身を消す。

    ブランチの DB は main の DB のコピーなので、main のファイルを指す行もある。
    今の置き場所に無いものは、よそで使われているかもしれないので、消さない。
    """
    if file.storage_root.location == storage.location:
        storage.delete(file.path)
