"""会社だけが使えるエンドポイントを呼んで、会社かどうかの確かめ方を確かめる。"""

import sys

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Connection, select
from sqlalchemy.orm import Session

from app.companies import register
from app.companies.models import Company
from tests.cognito_tokens import login_as

COGNITO_SUB = "0f6c1c52-5a0e-4f0c-9d0e-3b7f0a1d2c3e"


@pytest.fixture
def company(session: Session) -> Company:
    company = Company(cognito_sub="company-1", name="見本不動産")
    session.add(company)
    session.commit()
    return company


@pytest.mark.usefixtures("cognito_keys")
def test_company_is_accepted(client: TestClient, company: Company):
    response = client.get("/api/companies/me", headers=login_as("company-1", groups=["company"]))

    assert response.status_code == 200
    assert response.json() == {"id": company.id, "name": "見本不動産"}


@pytest.mark.usefixtures("cognito_keys", "company")
@pytest.mark.parametrize("groups", [None, ["another-group"]])
def test_person_outside_the_company_group_is_refused(client: TestClient, groups: list[str] | None):
    response = client.get("/api/companies/me", headers=login_as("company-1", groups=groups))

    assert response.status_code == 403
    assert response.json() == {
        "detail": "不動産会社だけが使えます。会社のアカウントでログインし直してください"
    }


@pytest.mark.usefixtures("cognito_keys", "company")
def test_company_not_registered_yet_is_refused(client: TestClient):
    response = client.get("/api/companies/me", headers=login_as("company-2", groups=["company"]))

    assert response.status_code == 403
    assert response.json() == {"detail": "会社がまだ登録されていません。管理者に連絡してください"}


def test_request_without_a_token_is_refused(client: TestClient):
    assert client.get("/api/companies/me").status_code == 401


def test_register_command_saves_the_company(
    connection: Connection, session: Session, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(register, "engine", connection)

    # 同じ人をもう一度登録すると、会社名だけが変わる
    for name in ("見本不動産", "見本ホーム"):
        monkeypatch.setattr(sys, "argv", ["register", name, COGNITO_SUB])
        register.main()

    companies = session.execute(select(Company.name, Company.cognito_sub)).all()
    assert companies == [("見本ホーム", COGNITO_SUB)]


def test_register_command_refuses_an_email_address(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(sys, "argv", ["register", "見本不動産", "person@example.com"])

    with pytest.raises(SystemExit):
        register.main()
