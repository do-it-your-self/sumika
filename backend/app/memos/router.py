from fastapi import APIRouter, HTTPException, Response
from sqlalchemy import select
from sqlalchemy.orm import joinedload

from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.memos.models import Memo
from app.memos.ownership import OwnMemo, OwnMemos
from app.memos.schemas import MemoDetail, MemoNote, MemoScene, MemoSummary, NewMemo
from app.memos.writing import THUMBNAIL_TYPE, delete_memo, rewrite_note, save_memo
from app.objects.models import SceneObject
from app.scans.stored_files import ScanStorage
from app.uploads.storage import UploadStorage
from app.viewing.default_scan import default_scan_of
from app.viewing.record_owner import CurrentRecordOwner
from app.viewing.viewable_properties import ViewableProperty

router = APIRouter(responses=UNAUTHORIZED | NOT_FOUND)

# サムネイルと、長い手書きの線が入る大きさ。
# ログインを確かめる前に本文を受け取るので、ログインしていない人が送れる大きさも、これで決まる
MAX_MEMO_BYTES = 2_000_000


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
        415: {"model": ErrorMessage, "description": "サムネイルが JPEG ではない"},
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
    max_body_size=MAX_MEMO_BYTES,
    responses={413: {"model": ErrorMessage, "description": "メモが大きすぎる"}},
)
def update_memo_note(note: MemoNote, memo: OwnMemo, session: DatabaseSession) -> MemoDetail:
    """残したメモのノートを書き直す。"""
    rewrite_note(session, memo, note)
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
        200: {"content": {THUMBNAIL_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def get_memo_thumbnail(memo: OwnMemo, storage: UploadStorage) -> Response:
    """メモを書いたときの画面。"""
    if memo.root != storage.location:
        raise HTTPException(404, "サムネイルが、今の保存先にありません")
    return Response(
        storage.read(memo.thumbnail_path),
        media_type=THUMBNAIL_TYPE,
        # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
        headers={"Cache-Control": "no-store"},
    )


@router.delete("/memos/{memo_id}", operation_id="deleteMemo", status_code=204)
def remove_memo(memo: OwnMemo, session: DatabaseSession, storage: UploadStorage) -> None:
    delete_memo(session, storage, memo)
