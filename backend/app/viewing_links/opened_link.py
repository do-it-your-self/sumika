"""内見用の URL から開いた人が送る、URL の文字列とパスワードを確かめる。"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.authentication.access_token import BearerCredentials, LoginRequired
from app.database import DatabaseSession
from app.viewing_links.models import ViewingLink

# 画面は、アクセストークンの代わりに「viewing-link:{token}:{パスワード}」を送る。
# frontend/src/viewing-links/opened-link.ts と同じにする
PREFIX = "viewing-link:"


def is_link_credential(credential: str) -> bool:
    return credential.startswith(PREFIX)


def verify_link(credential: str, session: Session) -> ViewingLink:
    """リクエストのたびに確かめるので、無効にした URL は、内見の途中でもすぐに使えなくなる。"""
    token, _, password = credential.removeprefix(PREFIX).partition(":")
    link = session.scalars(
        select(ViewingLink).where(
            ViewingLink.token == token,
            ViewingLink.password == password,
            ViewingLink.disabled_at.is_(None),
        )
    ).one_or_none()
    if link is None:
        # URL や物件があることを知らせないように、どの理由でも同じ返事にする
        raise HTTPException(404, "URL が使えないか、パスワードが違います")
    return link


def find_opened_link(credentials: BearerCredentials, session: DatabaseSession) -> ViewingLink:
    if credentials is None or not is_link_credential(credentials.credentials):
        raise LoginRequired
    return verify_link(credentials.credentials, session)


# 送られてきた、内見用の URL。使えなければ 404 を返す
OpenedLink = Annotated[ViewingLink, Depends(find_opened_link)]
