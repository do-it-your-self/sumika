from collections.abc import Iterator
from typing import Annotated

from fastapi import Depends
from sqlalchemy import BigInteger, Identity, create_engine
from sqlalchemy.orm import DeclarativeBase, Session, mapped_column

from app.settings import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)

# 自動で番号が付く主キー
AutoId = Annotated[int, mapped_column(BigInteger, Identity(), primary_key=True)]


class Base(DeclarativeBase):
    """すべてのテーブルの親。Alembic はここに登録されたテーブルを見る。"""


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session


DatabaseSession = Annotated[Session, Depends(get_session)]
