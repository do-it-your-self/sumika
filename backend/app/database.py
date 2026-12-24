from collections.abc import Callable, Iterator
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


def open_session() -> Session:
    # 閉じたあとに使うと、借りた接続がいつ返るか分からないので、エラーにする
    return Session(engine, close_resets_only=False)


def get_session() -> Iterator[Session]:
    with open_session() as session:
        yield session


# 応答を送り始める前に閉じるので、相手がゆっくり受け取っても、接続を持ち続けない。
# yield で少しずつ返すエンドポイントは、閉じたあとに本体が動くので、
# SessionOpener で自分の Session を開く
DatabaseSession = Annotated[Session, Depends(get_session, scope="function")]


def get_session_opener() -> Callable[[], Session]:
    return open_session


SessionOpener = Annotated[Callable[[], Session], Depends(get_session_opener)]
