"""開発中に、この PC の画面からだけ、ログインなしで使えるようにする。

startup.bat で起動したときだけ働く。本番とテストでは、設定が無いので、いつもログインが要る。
"""

from typing import Any

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.settings import settings

# 画面が、アクセストークンの代わりに送る値。
# frontend/src/authentication/development-login.ts と同じにする。
# 何も送らない人まで通すと、ほかのサイトを開いただけで、そこから API を呼べてしまう
USER_TOKEN = "development-user"
COMPANY_TOKEN = "development-company"


def find_development_claims(
    token: str, client_host: str | None, session: Session
) -> dict[str, Any] | None:
    """アクセストークンの中身の代わり。ログインなしで使わせてはいけないときは None を返す。"""
    # 画面は同じ LAN の機器からも開けるので、ほかの機器の人には、ログインしてもらう
    if not settings.development_login or client_host != "127.0.0.1":
        return None
    if token == USER_TOKEN:
        return {"sub": USER_TOKEN}
    if token == COMPANY_TOKEN:
        return {"sub": _find_or_create_company(session), "cognito:groups": ["company"]}
    return None


def _find_or_create_company(session: Session) -> str:
    """最初に登録した会社の ID。もう DB にある物件を、そのまま開けるようにする。"""
    # 仮の会社を作ったあとで本物の会社を登録したら、本物のほうを使う
    is_placeholder = Company.cognito_sub == COMPANY_TOKEN
    first = select(Company.cognito_sub).order_by(is_placeholder, Company.id).limit(1)
    cognito_sub = session.scalar(first)
    if cognito_sub is None:
        # 初めてのリクエストが同時に来ても、行は 1 つにする
        session.execute(
            insert(Company)
            .values(cognito_sub=COMPANY_TOKEN, name="開発用の会社")
            .on_conflict_do_nothing()
        )
        session.commit()
        cognito_sub = session.scalars(first).one()
    return cognito_sub
