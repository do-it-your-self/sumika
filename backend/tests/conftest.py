"""テストは、開発用とは別の DB（名前の末尾に _test が付く）で動かす。DB は毎回作り直す。"""

from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import boto3
import pytest
from alembic import command
from alembic.config import Config
from botocore.config import Config as ClientConfig
from fastapi.testclient import TestClient
from jwt import PyJWKClient
from moto import mock_aws
from pydantic import SecretStr
from sqlalchemy import Connection, create_engine, make_url, text
from sqlalchemy.orm import Session

from app.settings import settings

# app.database は、読み込んだときの設定で接続先を決める。その前にテスト用の DB へ向ける
development = make_url(settings.database_url)
settings.database_url = development.set(database=f"{development.database}_test").render_as_string(
    hide_password=False
)
# ログインも、本物の Cognito ではなく、テスト用の値で確かめる
settings.cognito_user_pool_id = "ap-northeast-1_TestPool"
settings.cognito_web_client_id = "test-web-client"
settings.development_login = False
# .env にキーがあっても、本物の OpenAI には送らない
settings.openai_api_key = SecretStr("")

from app.authentication import access_token  # noqa: E402
from app.companies.models import Company  # noqa: E402
from app.database import engine, get_session, get_session_opener  # noqa: E402
from app.document_reading.file_reading import get_reading_client  # noqa: E402
from app.kinds.sync import sync_kinds  # noqa: E402
from app.main import app  # noqa: E402
from app.scans.stored_files import get_scan_storage  # noqa: E402
from app.uploads.storage import LocalFolder, S3Bucket, get_upload_storage  # noqa: E402
from tests.cognito_tokens import PUBLIC_KEYS, login_as  # noqa: E402
from tests.sample_property import property_scan, save_property  # noqa: E402
from tests.sample_scan import SampleScan, save, save_sample_scan  # noqa: E402

BUCKET = "sample-uploads"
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
    def open_test_session() -> Session:
        return Session(connection, join_transaction_mode="create_savepoint")

    def get_test_session() -> Iterator[Session]:
        with open_test_session() as session:
            yield session

    app.dependency_overrides[get_session] = get_test_session
    app.dependency_overrides[get_session_opener] = lambda: open_test_session
    # 本物の AI には送らない
    app.dependency_overrides[get_reading_client] = lambda: None
    yield TestClient(app)
    app.dependency_overrides.clear()


@pytest.fixture
def cognito_keys(monkeypatch: pytest.MonkeyPatch) -> None:
    """Cognito が公開している鍵の代わりに、テスト用の鍵を渡す。"""

    def fetch_data(client: PyJWKClient) -> dict[str, Any]:
        assert client.uri == (
            "https://cognito-idp.ap-northeast-1.amazonaws.com"
            "/ap-northeast-1_TestPool/.well-known/jwks.json"
        )
        return PUBLIC_KEYS

    monkeypatch.setattr(PyJWKClient, "fetch_data", fetch_data)
    # 前のテストで取った鍵を使い回さない
    monkeypatch.setattr(access_token, "public_keys", PyJWKClient(access_token.public_keys.uri))


@pytest.fixture
def logged_in(client: TestClient, cognito_keys: None) -> None:
    """client のリクエストを、ログインした人からのものにする。"""
    client.headers.update(login_as("person-1"))


@pytest.fixture
def logged_in_as_company(client: TestClient, cognito_keys: None) -> None:
    client.headers.update(login_as("company-1", groups=["company"]))


@pytest.fixture
def uploads() -> Iterator[Path]:
    """リポジトリの uploads/ の代わりに、一時フォルダーへ置く。"""
    with TemporaryDirectory() as directory:
        folder = Path(directory)
        app.dependency_overrides[get_upload_storage] = lambda: LocalFolder(folder)
        yield folder


@pytest.fixture
def bucket() -> Iterator[S3Bucket]:
    """本物の S3 の代わりの、空のバケット。"""
    with mock_aws():
        client = boto3.client(
            "s3",
            region_name="ap-northeast-1",
            aws_access_key_id="test",
            aws_secret_access_key="test",
            config=ClientConfig(signature_version="s3v4"),
        )
        client.create_bucket(
            Bucket=BUCKET, CreateBucketConfiguration={"LocationConstraint": "ap-northeast-1"}
        )
        yield S3Bucket(client, BUCKET)


@pytest.fixture
def image_dir() -> Iterator[Path]:
    with TemporaryDirectory() as directory:
        yield Path(directory)


@pytest.fixture
def sample(session: Session, image_dir: Path) -> SampleScan:
    app.dependency_overrides[get_scan_storage] = lambda: LocalFolder(image_dir)
    return save_sample_scan(session, "sample-house", image_dir)


@pytest.fixture
def owner(session: Session) -> Company:
    save(session, Company(cognito_sub="company-2", name="見本ホーム"))
    return save(session, Company(cognito_sub="company-1", name="見本不動産"))


@pytest.fixture
def listed_sample(session: Session, sample: SampleScan, owner: Company) -> SampleScan:
    """掲載中の物件に付いている、見本の家。"""
    save_property(session, owner, [property_scan(session, sample.scan)])
    return sample
