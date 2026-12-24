"""ログイン中の人を、会話のような、その人だけのものの持ち主として DB から探す。"""

from typing import Annotated

from fastapi import Depends

from app.authentication.access_token import AccessTokenClaims
from app.database import DatabaseSession
from app.users.current_user import find_or_create_user
from app.users.models import User


def find_person(claims: AccessTokenClaims, session: DatabaseSession) -> User:
    """会社の人も、物件を見て試したときの記録を持てるように、役では分けない。"""
    return find_or_create_user(claims["sub"], session)


# ログイン中の人。ログインしていなければ 401 を返す
LoggedInPerson = Annotated[User, Depends(find_person)]
