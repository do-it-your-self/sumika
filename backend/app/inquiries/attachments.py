"""問い合わせの文に、ファイルを添え、メモを引用する。

ファイルの中身は保存先に、場所は DB に入れる。
"""

from uuid import uuid4

from fastapi import HTTPException, UploadFile
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.inquiries.models import InquiryMessageFile
from app.memos.models import Memo
from app.properties.models import Property, PropertyScan
from app.uploads.content_types import detect_content_type
from app.uploads.document_paths import inquiry_file_path
from app.uploads.storage import LocalFolder, S3Bucket
from app.uploads.storage_roots import ensure_storage_root
from app.viewing.record_owner import RecordOwner

# 画面でも、送る前に同じ大きさと数で断る（frontend/src/inquiries/attached-files.ts）
MAX_FILES = 5
MAX_FILE_BYTES = 15 * 1024 * 1024
MAX_MEMOS = 5
# 公開の環境では Cloudflare が 100 MB を超えるリクエストを断るので、それより小さくする
MAX_MESSAGE_BYTES = MAX_FILES * MAX_FILE_BYTES + 100_000


def check_files(files: list[UploadFile]) -> list[str]:
    """添えられるファイルか確かめて、中身の種類を返す。"""
    if len(files) > MAX_FILES:
        raise HTTPException(413, f"ファイルは、1 回に {MAX_FILES} つまでにしてください")
    content_types = []
    for file in files:
        if file.size > MAX_FILE_BYTES:
            raise HTTPException(413, "ファイルは、1 つ 15 MB までにしてください")
        content_type = detect_content_type(file.file)
        if content_type is None:
            raise HTTPException(415, "添えられるのは、PDF と画像（JPEG、PNG、WebP）だけです")
        content_types.append(content_type)
    return content_types


def save_files(
    session: Session, storage: LocalFolder | S3Bucket, property_id: int, files: list[UploadFile]
) -> list[InquiryMessageFile]:
    """中身を保存先に置く。文を残せなかったら、呼んだ側が forget_files で消す。"""
    content_types = check_files(files)
    # 大きいファイルは送るのに時間がかかる。その間、DB の接続をほかのリクエストに返しておく
    session.commit()
    saved: list[InquiryMessageFile] = []
    try:
        for file, content_type in zip(files, content_types, strict=True):
            # 元の名前には、パスに使えない文字や、同じ名前のものがある
            path = inquiry_file_path(property_id, uuid4().hex)
            storage.save(path, file.file, content_type)
            saved.append(
                InquiryMessageFile(
                    original_name=file.filename or "ファイル",
                    content_type=content_type,
                    bytes=file.size,
                    path=path,
                    root=storage.location,
                )
            )
        ensure_storage_root(session, storage)
    except Exception:
        forget_files(storage, saved)
        raise
    return saved


def forget_files(storage: LocalFolder | S3Bucket, files: list[InquiryMessageFile]) -> None:
    for file in files:
        storage.delete(file.path)


def find_quoted_memos(
    session: Session, owner: RecordOwner, chosen: Property, memo_ids: list[int]
) -> list[Memo]:
    """内見している人が、この物件に自分で書いたメモだけを引用できる。"""
    unique_ids = list(dict.fromkeys(memo_ids))
    if len(unique_ids) > MAX_MEMOS:
        raise HTTPException(422, f"メモは、1 回に {MAX_MEMOS} つまで引用できます")
    if not unique_ids:
        return []
    memos = session.scalars(
        select(Memo)
        .join(PropertyScan, Memo.property_scan_id == PropertyScan.id)
        .where(
            Memo.id.in_(unique_ids),
            PropertyScan.property_id == chosen.id,
            owner.owns(Memo),
        )
    ).all()
    found = {memo.id: memo for memo in memos}
    if len(found) != len(unique_ids):
        # ほかの人のメモがあることは知らせない
        raise HTTPException(404, "引用するメモが見つかりません")
    return [found[memo_id] for memo_id in unique_ids]
