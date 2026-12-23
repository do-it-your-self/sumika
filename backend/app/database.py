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
    # 閉じたあとに使うと、借りた接続がいつ返るか分からないので、エラーにする
    with Session(engine, close_resets_only=False) as session:
        yield session


# 応答を送り始める前に閉じるので、相手がゆっくり受け取っても、接続を持ち続けない。
# yield で少しずつ返すエンドポイントは、閉じたあとに本体が動くので、中で自分の Session を開く
DatabaseSession = Annotated[Session, Depends(get_session, scope="function")]
