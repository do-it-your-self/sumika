"""だれが、どのメモを使えるか。

見てよい物件に、ログイン中の人が自分で書いたものだけを使える。
"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select

from app.authentication.access_token import AccessTokenClaims
from app.companies.models import Company
from app.database import DatabaseSession
from app.memos.models import Memo
from app.properties.models import Property, PropertyScan
from app.users.current_user import find_or_create_user
from app.users.models import User
from app.viewing.viewable_properties import is_viewable_by


def find_memo_author(claims: AccessTokenClaims, session: DatabaseSession) -> User:
    """メモを書く人。一般ユーザーも会社も、自分のメモを書ける。"""
    return find_or_create_user(claims["sub"], session)


MemoAuthor = Annotated[User, Depends(find_memo_author)]


def find_own_memo(
    memo_id: int, author: MemoAuthor, claims: AccessTokenClaims, session: DatabaseSession
) -> Memo:
    row = session.scalar(
        select(Memo)
        .join(PropertyScan, Memo.property_scan_id == PropertyScan.id)
        .join(Property, PropertyScan.property_id == Property.id)
        .join(Company, Property.company_id == Company.id)
        .where(Memo.id == memo_id, Memo.user_id == author.id, is_viewable_by(claims))
    )
    if row is None:
        # ほかの人のメモがあることも知らせないように、無いときと同じ返事にする
        raise HTTPException(404, "メモが見つかりません")
    return row


# パスの {memo_id} が指すメモ
OwnMemo = Annotated[Memo, Depends(find_own_memo)]
