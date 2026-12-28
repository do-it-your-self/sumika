"""メモを残す、書き直す、消す。サムネイルは保存先に、ほかは DB に入れる。"""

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
from app.uploads.document_paths import memo_thumbnail_path
from app.uploads.storage import LocalFolder, S3Bucket
from app.uploads.storage_roots import ensure_storage_root
from app.viewing.record_owner import RecordOwner

THUMBNAIL_TYPE = "image/jpeg"


def save_memo(
    session: Session,
    storage: LocalFolder | S3Bucket,
    scan_storage: LocalFolder | S3Bucket,
    owner: RecordOwner,
    seen: PropertyScan,
    content: NewMemo,
) -> Memo:
    thumbnail = BytesIO(content.thumbnail)
    if detect_content_type(thumbnail) != THUMBNAIL_TYPE:
        raise HTTPException(415, "サムネイルは、JPEG の画像にしてください")

    seen_from = (content.viewpoint.x, content.viewpoint.y, content.viewpoint.z)
    scene_object, anchor = find_pointed_object(
        session, scan_storage, seen.scan_id, seen_from, content.anchor, content.splats
    )
    if content.object_id is not None:
        # 囲みの札に出た物と、メモの物をそろえる
        scene_object = _find_circled_object(session, seen.scan_id, content.object_id)
    path = memo_thumbnail_path(seen.property_id, uuid4().hex)
    memo = Memo(
        user_id=owner.user_id,
        viewing_link_id=owner.viewing_link_id,
        property_scan_id=seen.id,
        object=scene_object,
        anchor=anchor,
        thumbnail_path=path,
        root=storage.location,
        created_at=datetime.now(UTC),
        **content.model_dump(exclude={"thumbnail", "anchor", "splats", "object_id"}),
    )
    # 送るのに時間がかかることがある。その間、DB の接続をほかのリクエストに返しておく
    session.commit()
    storage.save(path, thumbnail, THUMBNAIL_TYPE)
    try:
        ensure_storage_root(session, storage)
        session.add(memo)
        session.commit()
    except Exception:
        storage.delete(path)
        raise
    return memo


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
        storage.delete(memo.thumbnail_path)
    session.delete(memo)
    session.commit()
