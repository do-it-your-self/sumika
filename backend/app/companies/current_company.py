"""ログイン中の不動産会社を DB から探す。"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select

from app.authentication.roles import CompanySub
from app.companies.models import Company
from app.database import DatabaseSession


def find_company(cognito_sub: CompanySub, session: DatabaseSession) -> Company:
    """会社名が要るので、DB の行は自動では作らない。管理する人が、先に登録しておく。"""
    company = session.scalars(
        select(Company).where(Company.cognito_sub == cognito_sub)
    ).one_or_none()
    if company is None:
        raise HTTPException(403, "会社がまだ登録されていません。管理者に連絡してください")
    return company


# ログイン中の不動産会社。ログインしていなければ 401、会社でなければ 403 を返す
CurrentCompany = Annotated[Company, Depends(find_company)]
