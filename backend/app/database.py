from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session

from app.settings import settings

engine = create_engine(settings.database_url, pool_pre_ping=True)


class Base(DeclarativeBase):
    """すべてのテーブルの親。Alembic はここに登録されたテーブルを見る。"""


def get_session() -> Iterator[Session]:
    with Session(engine) as session:
        yield session
