"""資料にファイルを添える、外す。中身は保存先に、場所は DB に入れる。"""

from datetime import UTC, datetime
from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy.orm import Session

from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.property_documents.thumbnails import thumbnail_path
from app.uploads.content_types import detect_content_type
from app.uploads.document_paths import document_file_path
from app.uploads.storage import LocalFolder, S3Bucket
from app.uploads.storage_roots import ensure_storage_root

# 画面でも、送る前に同じ大きさで断る（frontend/src/property-documents/choose-files.ts）。
# 公開の環境では Cloudflare が 100 MB を超えるリクエストを断るので、それより小さくする
MAX_FILE_BYTES = 90 * 1024 * 1024


def attach_file(
    session: Session, storage: LocalFolder | S3Bucket, document: PropertyDocument, file: UploadFile
) -> PropertyDocumentFile:
    if file.size > MAX_FILE_BYTES:
        raise HTTPException(413, "ファイルは、1 つ 90 MB までにしてください")
    content_type = detect_content_type(file.file)
    if content_type is None:
        raise HTTPException(415, "添えられるのは、PDF と画像（JPEG、PNG、WebP）だけです")

    # 元の名前には、パスに使えない文字や、同じ名前のものがある
    path = document_file_path(document.property_id, document.id, uuid4().hex)
    # 大きいファイルは送るのに時間がかかる。その間、DB の接続をほかのリクエストに返しておく
    session.commit()
    storage.save(path, file.file, content_type)
    try:
        ensure_storage_root(session, storage)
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


def delete_content(storage: LocalFolder | S3Bucket, file: PropertyDocumentFile) -> None:
    """ファイルの中身を、小さい絵と一緒に消す。

    ブランチの DB は main の DB のコピーなので、main のファイルを指す行もある。
    今の置き場所に無いものは、よそで使われているかもしれないので、消さない。
    """
    if file.storage_root.location == storage.location:
        storage.delete(file.path)
        storage.delete(thumbnail_path(file.path))
