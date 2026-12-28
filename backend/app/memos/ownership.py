"""だれが、どのメモを使えるか。

自分が書いたメモだけを扱う。サムネイルには家の中が写るので、物件を見られなくなったら、
その物件のメモも使えない。メモがあったことだけが分かる。もう一度見られるようになれば、また使える。
"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import Select, select

from app.companies.models import Company
from app.database import DatabaseSession
from app.memos.models import Memo
from app.properties.models import Property, PropertyScan
from app.viewing.record_owner import CurrentRecordOwner
from app.viewing.viewable_properties import is_viewable_by
from app.viewing.viewer import CurrentViewer


def select_own_memos(
    owner: CurrentRecordOwner, viewer: CurrentViewer
) -> Select[tuple[Memo, PropertyScan, Property, bool]]:
    return (
        select(Memo, PropertyScan, Property, is_viewable_by(viewer))
        .join(PropertyScan, Memo.property_scan_id == PropertyScan.id)
        .join(Property, PropertyScan.property_id == Property.id)
        .join(Company, Property.company_id == Company.id)
        .where(owner.owns(Memo))
    )


# 内見している人のメモを、書いたスキャン、物件、中身を見られるかどうかと一緒に読む問い合わせ
OwnMemos = Annotated[Select[tuple[Memo, PropertyScan, Property, bool]], Depends(select_own_memos)]


def find_own_memo(memo_id: int, own: OwnMemos, session: DatabaseSession) -> Memo:
    found = session.execute(own.where(Memo.id == memo_id)).one_or_none()
    if found is None:
        # ほかの人のメモがあることは知らせない
        raise HTTPException(404, "メモが見つかりません")
    memo, _seen, _chosen, is_viewable = found
    if not is_viewable:
        raise HTTPException(404, "物件の掲載が終わったため、このメモは見られません")
    return memo


# パスの {memo_id} が指すメモ。使えなければ 404 を返す
OwnMemo = Annotated[Memo, Depends(find_own_memo)]
