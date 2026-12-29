"""メモを残す、書き直す、消す。サムネイルと画像は保存先に、ほかは DB に入れる。"""

from datetime import UTC, datetime
from io import BytesIO
from uuid import uuid4

from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.memos.models import Memo
from app.memos.schemas import MemoNote, NewMemo
from app.objects.models import SceneObject
from app.objects.pointed_object import find_pointed_object
from app.properties.models import PropertyScan
from app.uploads.content_types import detect_content_type
from app.uploads.document_paths import memo_picture_path
from app.uploads.storage import LocalFolder, S3Bucket
from app.uploads.storage_roots import ensure_storage_root
from app.viewing.record_owner import RecordOwner

PICTURE_TYPE = "image/jpeg"
# AI で変える前と後の画像の、1 枚の上限
MAX_PICTURE_BYTES = 4_000_000


def save_memo(
    session: Session,
    storage: LocalFolder | S3Bucket,
    scan_storage: LocalFolder | S3Bucket,
    owner: RecordOwner,
    seen: PropertyScan,
    content: NewMemo,
) -> Memo:
    if detect_content_type(BytesIO(content.thumbnail)) != PICTURE_TYPE:
        raise HTTPException(415, "サムネイルは、JPEG の画像にしてください")
    for picture in (content.original_picture, content.edited_picture):
        _check_picture(picture)

    seen_from = (content.viewpoint.x, content.viewpoint.y, content.viewpoint.z)
    scene_object, anchor = find_pointed_object(
        session, scan_storage, seen.scan_id, seen_from, content.anchor, content.splats
    )
    if content.object_id is not None:
        # 囲みの札に出た物と、メモの物をそろえる
        scene_object = _find_circled_object(session, seen.scan_id, content.object_id)
    pictures = {
        "thumbnail_path": content.thumbnail,
        "original_picture_path": content.original_picture,
        "edited_picture_path": content.edited_picture,
    }
    files = {
        column: (memo_picture_path(seen.property_id, uuid4().hex), picture)
        for column, picture in pictures.items()
        if picture is not None
    }
    memo = Memo(
        user_id=owner.user_id,
        viewing_link_id=owner.viewing_link_id,
        property_scan_id=seen.id,
        object=scene_object,
        anchor=anchor,
        root=storage.location,
        created_at=datetime.now(UTC),
        **{column: path for column, (path, _) in files.items()},
        **content.model_dump(
            include={"strokes", "text", "note_strokes", "viewpoint"},
        ),
    )
    # 送るのに時間がかかることがある。その間、DB の接続をほかのリクエストに返しておく
    session.commit()
    try:
        for path, picture in files.values():
            storage.save(path, BytesIO(picture), PICTURE_TYPE)
        ensure_storage_root(session, storage)
        session.add(memo)
        session.commit()
    except Exception:
        for path, _ in files.values():
            storage.delete(path)
        raise
    return memo


def _check_picture(picture: bytes | None) -> None:
    if picture is None:
        return
    if len(picture) > MAX_PICTURE_BYTES:
        raise HTTPException(413, "画像が大きすぎます")
    if detect_content_type(BytesIO(picture)) != PICTURE_TYPE:
        raise HTTPException(415, "画像は、JPEG の画像にしてください")


def _find_circled_object(session: Session, scan_id: int, object_id: int) -> SceneObject:
    query = select(SceneObject).where(SceneObject.id == object_id, SceneObject.scan_id == scan_id)
    found = session.scalars(query).one_or_none()
    if found is None:
        raise HTTPException(404, "囲んだ物が、この家にありません")
    return found


def rewrite_note(session: Session, memo: Memo, note: MemoNote) -> None:
    """ノートを書き直す。家の画面の線と、札を立てる所と、画面の画像は変えない。"""
    if not (memo.strokes or note.text.strip() or note.note_strokes):
        raise HTTPException(422, "何か書いてから残してください")
    memo.text = note.text
    memo.note_strokes = note.note_strokes
    session.commit()


def delete_memo(session: Session, storage: LocalFolder | S3Bucket, memo: Memo) -> None:
    # ブランチの DB は main の DB のコピーなので、main の画像を指す行もある。それは消さない
    if memo.root == storage.location:
        for path in (memo.thumbnail_path, memo.original_picture_path, memo.edited_picture_path):
            if path is not None:
                storage.delete(path)
    session.delete(memo)
    session.commit()
