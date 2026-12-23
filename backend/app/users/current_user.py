"""ログイン中の一般ユーザーを DB から探す。"""

from typing import Annotated

from fastapi import Depends
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.authentication.roles import GeneralUserSub
from app.database import DatabaseSession
from app.users.models import User


def find_or_create_user(cognito_sub: GeneralUserSub, session: DatabaseSession) -> User:
    """アカウントは Cognito に作られるので、DB の行は、初めて API を呼んだときに作る。"""
    same_person = select(User).where(User.cognito_sub == cognito_sub)
    user = session.scalars(same_person).one_or_none()
    if user is None:
        # 初めてのリクエストが同時に来ても、行は 1 つにする
        session.execute(insert(User).values(cognito_sub=cognito_sub).on_conflict_do_nothing())
        session.commit()
        user = session.scalars(same_person).one()
    return user


# ログイン中の一般ユーザー。ログインしていなければ 401、会社なら 403 を返す
CurrentUser = Annotated[User, Depends(find_or_create_user)]
