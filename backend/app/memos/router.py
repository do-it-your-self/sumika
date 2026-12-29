from typing import Literal
from uuid import UUID

from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.memos.models import Memo
from app.memos.ownership import OwnMemo, OwnMemos
from app.memos.schemas import MemoDetail, MemoNote, MemoScene, MemoSummary, NewMemo
from app.memos.writing import PICTURE_TYPE, delete_memo, rewrite_note, save_memo
from app.objects.models import SceneObject
from app.scans.stored_files import ScanStorage
from app.uploads.storage import LocalFolder, S3Bucket, UploadStorage
from app.viewing.default_scan import default_scan_of
from app.viewing.record_owner import CurrentRecordOwner
from app.viewing.viewable_properties import ViewableProperty

router = APIRouter(responses=UNAUTHORIZED | NOT_FOUND)

# 長い手書きの線と、一度に貼る 5 枚の画像（画面が縮めたもの）が入る大きさ
MAX_NOTE_BYTES = 4_000_000
# さらに、サムネイルと、AI で変える前と後の画像が入る大きさ。
# ログインを確かめる前に本文を受け取るので、ログインしていない人が送れる大きさも、これで決まる
MAX_MEMO_BYTES = 13_000_000


@router.get("/properties/{property_id}/memos", operation_id="listMemos")
def list_memos(
    chosen: ViewableProperty, owner: CurrentRecordOwner, session: DatabaseSession
) -> list[MemoDetail]:
    """いま見せている家に、自分が書いたメモを、書いた順に返す。"""
    memos = session.scalars(
        select(Memo)
        .options(joinedload(Memo.object).joinedload(SceneObject.label))
        .where(Memo.property_scan_id == default_scan_of(chosen).id, owner.owns(Memo))
        .order_by(Memo.id)
    )
    return [MemoDetail.model_validate(row) for row in memos]


@router.post(
    "/properties/{property_id}/memos",
    operation_id="createMemo",
    status_code=201,
    max_body_size=MAX_MEMO_BYTES,
    responses={
        413: {"model": ErrorMessage, "description": "メモが大きすぎる"},
        415: {"model": ErrorMessage, "description": "サムネイルか画像が JPEG ではない"},
    },
)
def create_memo(
    content: NewMemo,
    chosen: ViewableProperty,
    owner: CurrentRecordOwner,
    session: DatabaseSession,
    storage: UploadStorage,
    scan_storage: ScanStorage,
) -> MemoDetail:
    """メモを残す。どの物に書いたかは、光線を遮った粒から決める。"""
    memo = save_memo(session, storage, scan_storage, owner, default_scan_of(chosen), content)
    return MemoDetail.model_validate(memo)


@router.put(
    "/memos/{memo_id}/note",
    operation_id="updateMemoNote",
    max_body_size=MAX_NOTE_BYTES,
    responses={
        413: {"model": ErrorMessage, "description": "メモが大きすぎる"},
        415: {"model": ErrorMessage, "description": "画像が JPEG ではない"},
    },
)
def update_memo_note(
    note: MemoNote, memo: OwnMemo, session: DatabaseSession, storage: UploadStorage
) -> MemoDetail:
    """残したメモのノートを書き直す。"""
    rewrite_note(session, storage, memo, note)
    return MemoDetail.model_validate(memo)


@router.get("/memos", operation_id="listOwnMemos")
def list_own_memos(own: OwnMemos, session: DatabaseSession) -> list[MemoSummary]:
    """自分がすべての物件に書いたメモを、新しい順に返す。"""
    rows = session.execute(
        own.options(joinedload(Memo.object).joinedload(SceneObject.label)).order_by(
            Memo.created_at.desc(), Memo.id.desc()
        )
    )
    summaries = []
    for memo, seen, chosen, is_viewable in rows:
        summary = MemoSummary(
            id=memo.id,
            property_id=chosen.id,
            property_name=chosen.name,
            created_at=memo.created_at,
        )
        if is_viewable:
            summary.scene = MemoScene.model_validate(memo, from_attributes=True)
            # 別のスキャンの家では、同じ視点に立っても、書いた所は見えない
            if not seen.is_default:
                summary.scene.viewpoint = None
        summaries.append(summary)
    return summaries


@router.get(
    "/memos/{memo_id}/thumbnail",
    operation_id="getMemoThumbnail",
    response_class=Response,
    responses={
        200: {"content": {PICTURE_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def get_memo_thumbnail(memo: OwnMemo, storage: UploadStorage) -> Response:
    """メモを書いたときの画面。"""
    return _send_picture(memo, memo.thumbnail_path, storage)


@router.get(
    "/memos/{memo_id}/pictures/{version}",
    operation_id="getMemoPicture",
    response_class=Response,
    responses={
        200: {"content": {PICTURE_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def get_memo_picture(
    version: Literal["original", "edited"], memo: OwnMemo, storage: UploadStorage
) -> Response:
    """AI で変える前（original）か、変えた後（edited）の画像。"""
    path = memo.edited_picture_path
    if version == "original":
        path = memo.original_picture_path
    if path is None:
        raise HTTPException(404, "このメモには、AI で変えた画像がありません")
    return _send_picture(memo, path, storage)


@router.get(
    "/memos/{memo_id}/images/{image_id}",
    operation_id="getMemoImage",
    response_class=Response,
    responses={
        200: {"content": {PICTURE_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def get_memo_image(image_id: UUID, memo: OwnMemo, storage: UploadStorage) -> Response:
    """ノートに貼った画像。"""
    for image in memo.images:
        if image["id"] == str(image_id):
            return _send_picture(memo, image["path"], storage)
    raise HTTPException(404, "画像が見つかりません")


def _send_picture(memo: Memo, path: str, storage: LocalFolder | S3Bucket) -> Response:
    if memo.root != storage.location:
        raise HTTPException(404, "画像が、今の保存先にありません")
    return Response(
        storage.read(path),
        media_type=PICTURE_TYPE,
        # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
        headers={"Cache-Control": "no-store"},
    )


@router.delete("/memos/{memo_id}", operation_id="deleteMemo", status_code=204)
def remove_memo(memo: OwnMemo, session: DatabaseSession, storage: UploadStorage) -> None:
    delete_memo(session, storage, memo)
