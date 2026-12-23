"""テストは、開発用とは別の DB（名前の末尾に _test が付く）で動かす。DB は毎回作り直す。"""

from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Connection, create_engine, make_url, text
from sqlalchemy.orm import Session

from app.settings import settings

# app.database は、読み込んだときの設定で接続先を決める。その前にテスト用の DB へ向ける
development = make_url(settings.database_url)
settings.database_url = development.set(database=f"{development.database}_test").render_as_string(
    hide_password=False
)

from app.database import engine, get_session  # noqa: E402
from app.kinds.sync import sync_kinds  # noqa: E402
from app.main import app  # noqa: E402
from tests.sample_scan import SampleScan, save_sample_scan  # noqa: E402

BACKEND_DIR = Path(__file__).parent.parent


@pytest.fixture(scope="session")
def alembic_config() -> Config:
    return Config(BACKEND_DIR / "alembic.ini")


@pytest.fixture(scope="session", autouse=True)
def database(alembic_config: Config) -> None:
    """空の DB にマイグレーションを流し、種類の一覧を入れる。"""
    server = create_engine(engine.url.set(database="postgres"), isolation_level="AUTOCOMMIT")
    with server.connect() as connection:
        connection.execute(text(f'DROP DATABASE IF EXISTS "{engine.url.database}"'))
        connection.execute(text(f'CREATE DATABASE "{engine.url.database}"'))
    server.dispose()

    command.upgrade(alembic_config, "head")
    with Session(engine) as session:
        sync_kinds(session)
        session.commit()


@pytest.fixture
def connection() -> Iterator[Connection]:
    """テストと API が一緒に使う接続。テストが終わったら、書いたものをすべて取り消す。"""
    with engine.connect() as connection:
        transaction = connection.begin()
        yield connection
        transaction.rollback()


@pytest.fixture
def session(connection: Connection) -> Iterator[Session]:
    with Session(connection, join_transaction_mode="create_savepoint") as session:
        yield session


@pytest.fixture
def client(connection: Connection) -> Iterator[TestClient]:
    def get_test_session() -> Iterator[Session]:
        with Session(connection, join_transaction_mode="create_savepoint") as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def image_dir() -> Iterator[Path]:
    with TemporaryDirectory() as directory:
        yield Path(directory)


@pytest.fixture
def sample(session: Session, image_dir: Path) -> SampleScan:
    return save_sample_scan(session, "sample-house", image_dir)
