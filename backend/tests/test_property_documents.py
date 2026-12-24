"""会社が、自分の物件の資料を書く。"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.properties.models import Property
from app.property_documents.models import PropertyDocument
from tests.cognito_tokens import login_as
from tests.sample_scan import save

pytestmark = pytest.mark.usefixtures("cognito_keys")

COMPANY = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
TEXT = {"title": "設計の理由", "body_md": "# 梁\n\n構造の梁を見せている。"}


@pytest.fixture
def property_id(session: Session) -> int:
    for cognito_sub in ("company-1", "company-2"):
        save(session, Company(cognito_sub=cognito_sub, name="見本不動産"))
    company = session.scalar(select(Company).where(Company.cognito_sub == "company-1"))
    row = save(
        session,
        Property(
            company_id=company.id,
            name="見本レジデンス 101",
            address="見本県見本市 1-2-3",
            deal_type="rent",
            layout="2LDK",
            floor_area_m2=64.8,
            published=False,
            listed_at=func.now(),
        ),
    )
    session.commit()
    return row.id


@pytest.fixture
def documents(property_id: int) -> str:
    return f"/api/companies/me/properties/{property_id}/documents"


@pytest.fixture
def document(client: TestClient, documents: str) -> str:
    created = client.post(documents, json=TEXT, headers=COMPANY).json()
    return f"/api/companies/me/property-documents/{created['id']}"


def test_written_document_appears_in_the_list(client: TestClient, documents: str):
    response = client.post(documents, json=TEXT, headers=COMPANY)

    assert response.status_code == 201
    created = response.json()
    assert created == {"id": created["id"], **TEXT}
    client.post(documents, json={"title": "図面", "body_md": None}, headers=COMPANY)
    listed = client.get(documents, headers=COMPANY).json()
    assert [(row["title"], row["body_md"]) for row in listed] == [
        ("設計の理由", TEXT["body_md"]),
        ("図面", None),
    ]


def test_document_can_be_rewritten(
    client: TestClient, session: Session, documents: str, document: str
):
    written = session.scalars(select(PropertyDocument)).one()
    created_at, updated_at = written.created_at, written.updated_at

    text = {"title": "直した題名", "body_md": "直した本文"}
    response = client.put(document, json=text, headers=COMPANY)

    assert response.status_code == 200
    assert client.get(documents, headers=COMPANY).json() == [response.json()]
    assert response.json().items() >= text.items()
    session.refresh(written)
    assert written.created_at == created_at
    assert written.updated_at > updated_at


def test_document_needs_a_title(client: TestClient, documents: str, document: str):
    for response in (
        client.post(documents, json=TEXT | {"title": " "}, headers=COMPANY),
        client.put(document, json=TEXT | {"title": ""}, headers=COMPANY),
    ):
        assert response.status_code == 422
    assert [row["title"] for row in client.get(documents, headers=COMPANY).json()] == ["設計の理由"]


def test_document_can_be_deleted(client: TestClient, documents: str, document: str):
    assert client.delete(document, headers=COMPANY).status_code == 204

    assert client.get(documents, headers=COMPANY).json() == []
    assert client.delete(document, headers=COMPANY).status_code == 404


def test_other_companies_cannot_touch_the_documents(
    client: TestClient, documents: str, document: str
):
    listed = client.get(documents, headers=COMPANY).json()

    for headers, status in (
        (ANOTHER_COMPANY, 404),
        (login_as("person-1"), 403),
        ({}, 401),
    ):
        for response in (
            client.get(documents, headers=headers),
            client.post(documents, json=TEXT, headers=headers),
            client.put(document, json=TEXT, headers=headers),
            client.delete(document, headers=headers),
        ):
            assert response.status_code == status
    assert client.get(documents, headers=COMPANY).json() == listed
