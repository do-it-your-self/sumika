"""開発中に、この PC からだけ、ログインなしで使えること。"""

from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.main import app
from app.settings import settings

USER = {"Authorization": "Bearer development-user"}
COMPANY = {"Authorization": "Bearer development-company"}


@pytest.fixture
def development(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "development_login", True)


@pytest.fixture
def this_pc(client: TestClient) -> Iterator[TestClient]:
    """この PC からつなぐ人。client は、DB をテスト用に差し替えるために使う。"""
    yield TestClient(app, client=("127.0.0.1", 50000))


@pytest.mark.usefixtures("development")
def test_general_user_can_use_the_api_without_login(
    this_pc: TestClient, monkeypatch: pytest.MonkeyPatch
):
    # Cognito の設定が無くても使える
    monkeypatch.setattr(settings, "cognito_user_pool_id", "")

    first = this_pc.get("/api/users/me", headers=USER)

    assert first.status_code == 200
    assert this_pc.get("/api/users/me", headers=USER).json() == first.json()
    assert this_pc.get("/api/companies/me", headers=USER).status_code == 403


@pytest.mark.usefixtures("development")
def test_company_is_created_if_there_is_none(this_pc: TestClient):
    first = this_pc.get("/api/companies/me", headers=COMPANY).json()

    assert first["name"] == "開発用の会社"
    assert this_pc.get("/api/companies/me", headers=COMPANY).json() == first


@pytest.mark.usefixtures("development")
def test_registered_company_is_used_if_there_is_one(this_pc: TestClient, session: Session):
    session.add(Company(cognito_sub="company-1", name="見本不動産"))
    session.commit()

    assert this_pc.get("/api/companies/me", headers=COMPANY).json()["name"] == "見本不動産"


@pytest.mark.usefixtures("development")
def test_company_registered_later_replaces_the_created_one(this_pc: TestClient, session: Session):
    this_pc.get("/api/companies/me", headers=COMPANY)
    session.add(Company(cognito_sub="company-1", name="見本不動産"))
    session.add(Company(cognito_sub="company-2", name="見本ホーム"))
    session.commit()

    assert this_pc.get("/api/companies/me", headers=COMPANY).json()["name"] == "見本不動産"


@pytest.mark.parametrize("login", [USER, COMPANY])
def test_login_is_required_unless_turned_on(this_pc: TestClient, login: dict[str, str]):
    assert this_pc.get("/api/users/me", headers=login).status_code == 401


@pytest.mark.usefixtures("development")
@pytest.mark.parametrize("login", [USER, COMPANY])
def test_login_is_required_from_other_devices(client: TestClient, login: dict[str, str]):
    another_device = TestClient(app, client=("192.168.0.2", 50000))

    assert another_device.get("/api/users/me", headers=login).status_code == 401


@pytest.mark.usefixtures("development")
def test_request_without_a_token_is_refused(this_pc: TestClient):
    """ほかのサイトから送られたリクエストには、画面が付ける値が無い。"""
    assert this_pc.get("/api/users/me").status_code == 401
