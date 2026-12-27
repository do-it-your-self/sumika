"""会社が、自分の物件の資料を書き、PDF や画像を添える。"""

import re
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.main import app
from app.properties.models import Property
from app.property_documents import attachments, thumbnails
from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.scans.models import StorageRoot
from app.uploads.storage import LocalFolder, get_upload_storage
from tests.cognito_tokens import login_as
from tests.sample_scan import save

pytestmark = pytest.mark.usefixtures("cognito_keys", "uploads")

COMPANY = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
TEXT = {"title": "設計の理由", "body_md": "# 梁\n\n構造の梁を見せている。"}
PDF = b"%PDF-1.7\n..."
PNG = b"\x89PNG\r\n\x1a\n..."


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


def attach(client: TestClient, document: str, name: str, content: bytes, **options: Any) -> Any:
    headers = options.get("headers", COMPANY)
    return client.post(f"{document}/files", files={"file": (name, content)}, headers=headers)


def saved_files(folder: Path) -> list[bytes]:
    return [path.read_bytes() for path in folder.rglob("*") if path.is_file()]


def test_written_document_appears_in_the_list(client: TestClient, documents: str):
    response = client.post(documents, json=TEXT, headers=COMPANY)

    assert response.status_code == 201
    created = response.json()
    assert created == {"id": created["id"], **TEXT, "files": []}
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


def test_attached_files_are_listed_in_order(
    client: TestClient, session: Session, documents: str, document: str, uploads: Path
):
    first = attach(client, document, "図面 1階.pdf", PDF)
    attach(client, document, "間取り.png", PNG)

    assert first.status_code == 201
    [listed] = client.get(documents, headers=COMPANY).json()
    assert listed["files"][0] == first.json()
    assert [
        (file["original_name"], file["content_type"], file["bytes"]) for file in listed["files"]
    ] == [
        ("図面 1階.pdf", "application/pdf", len(PDF)),
        ("間取り.png", "image/png", len(PNG)),
    ]
    # DB には場所だけを持つ
    for file, content in zip(
        session.scalars(select(PropertyDocumentFile).order_by(PropertyDocumentFile.id)),
        (PDF, PNG),
        strict=True,
    ):
        root = session.get(StorageRoot, file.root)
        assert (root.storage, Path(root.location)) == ("local", uploads)
        assert (uploads / file.path).read_bytes() == content
        # 物件と資料ごとに分けて置く
        assert re.fullmatch(rf"documents/\d+/{file.document_id}/\w{{32}}", file.path)


def test_file_added_after_a_removal_goes_last(client: TestClient, documents: str, document: str):
    first, _ = [attach(client, document, name, PDF).json() for name in ("1.pdf", "2.pdf")]
    client.delete(f"/api/companies/me/property-document-files/{first['id']}", headers=COMPANY)
    attach(client, document, "3.pdf", PDF)

    [listed] = client.get(documents, headers=COMPANY).json()
    assert [file["original_name"] for file in listed["files"]] == ["2.pdf", "3.pdf"]


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (PDF, "application/pdf"),
        (b"\r\n" + PDF, "application/pdf"),
        (b"\xff\xd8\xff\xe0...", "image/jpeg"),
        (PNG, "image/png"),
        (b"RIFF\x0a\x00\x00\x00WEBPVP8 ", "image/webp"),
    ],
)
def test_kind_is_decided_by_the_content(
    client: TestClient, document: str, content: bytes, content_type: str
):
    assert attach(client, document, "名前.txt", content).json()["content_type"] == content_type


@pytest.mark.parametrize("content", [b"", b"<svg onload='alert(1)'/>", b"RIFF....WAVE", b"PK\x03"])
def test_other_kinds_are_refused(client: TestClient, document: str, uploads: Path, content: bytes):
    response = attach(client, document, "図面.pdf", content)

    assert response.status_code == 415
    assert "PDF と画像" in response.json()["detail"]
    assert saved_files(uploads) == []


def test_large_file_is_refused(
    client: TestClient, document: str, uploads: Path, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(attachments, "MAX_FILE_BYTES", len(PDF))

    assert attach(client, document, "ちょうど.pdf", PDF).status_code == 201
    assert attach(client, document, "大きい.pdf", PDF + b".").status_code == 413
    assert saved_files(uploads) == [PDF]


def test_too_large_body_is_refused_before_login_is_checked(client: TestClient, document: str):
    content = b"." * (attachments.MAX_FILE_BYTES + 100_000)

    assert attach(client, document, "巨大.pdf", content, headers={}).status_code == 413


def test_removed_file_is_deleted_from_the_storage(
    client: TestClient, documents: str, document: str, uploads: Path
):
    file = attach(client, document, "図面.pdf", PDF).json()
    attach(client, document, "間取り.png", PNG)

    response = client.delete(
        f"/api/companies/me/property-document-files/{file['id']}", headers=COMPANY
    )

    assert response.status_code == 204
    [listed] = client.get(documents, headers=COMPANY).json()
    assert [file["original_name"] for file in listed["files"]] == ["間取り.png"]
    assert saved_files(uploads) == [PNG]


def test_deleting_a_document_deletes_its_files(
    client: TestClient, session: Session, documents: str, document: str, uploads: Path
):
    attach(client, document, "図面.pdf", PDF)

    assert client.delete(document, headers=COMPANY).status_code == 204
    assert client.get(documents, headers=COMPANY).json() == []
    assert session.scalar(select(func.count()).select_from(PropertyDocumentFile)) == 0
    assert saved_files(uploads) == []


def test_file_in_another_storage_is_kept(client: TestClient, document: str, uploads: Path):
    """ブランチの DB にコピーされた行は、main の uploads/ を指している。"""
    attach(client, document, "図面.pdf", PDF)
    with TemporaryDirectory() as directory:
        app.dependency_overrides[get_upload_storage] = lambda: LocalFolder(Path(directory))

        assert client.delete(document, headers=COMPANY).status_code == 204
    assert saved_files(uploads) == [PDF]


def test_content_is_not_left_when_the_row_cannot_be_saved(
    client: TestClient, document: str, uploads: Path
):
    # NUL 文字の入った名前は、DB に保存できない
    part = b'--x\r\nContent-Disposition: form-data; name="file"; filename="\0.pdf"\r\n\r\n'
    response = client.post(
        f"{document}/files",
        content=part + PDF + b"\r\n--x--\r\n",
        headers=COMPANY | {"Content-Type": "multipart/form-data; boundary=x"},
    )

    assert response.status_code == 422
    assert saved_files(uploads) == []


def test_other_companies_cannot_touch_the_documents(
    client: TestClient, documents: str, document: str, uploads: Path
):
    file = attach(client, document, "図面.pdf", PDF).json()
    listed = client.get(documents, headers=COMPANY).json()
    file_url = f"/api/companies/me/property-document-files/{file['id']}"

    for headers, status in (
        (ANOTHER_COMPANY, 404),
        (login_as("person-1"), 403),
        ({}, 401),
    ):
        for response in (
            client.get(documents, headers=headers),
            client.post(documents, json=TEXT, headers=headers),
            client.put(document, json=TEXT, headers=headers),
            attach(client, document, "よその.pdf", PDF, headers=headers),
            client.get(f"{file_url}/thumbnail", headers=headers),
            client.delete(file_url, headers=headers),
            client.delete(document, headers=headers),
        ):
            assert response.status_code == status
    assert client.get(documents, headers=COMPANY).json() == listed
    assert saved_files(uploads) == [PDF]


def picture(kind: str, size: tuple[int, int] = (1600, 800)) -> bytes:
    content = BytesIO()
    Image.new("RGB", size, "red").save(content, kind)
    return content.getvalue()


def thumbnail_url(file: dict[str, Any]) -> str:
    return f"/api/companies/me/property-document-files/{file['id']}/thumbnail"


@pytest.mark.parametrize("kind", ["JPEG", "PNG", "PDF"])
def test_thumbnail_is_small(client: TestClient, document: str, kind: str):
    file = attach(client, document, "居間", picture(kind)).json()

    response = client.get(thumbnail_url(file), headers=COMPANY)

    assert response.status_code == 200
    assert response.headers["Content-Type"] == "image/jpeg"
    assert response.headers["Cache-Control"] == "no-store"
    with Image.open(BytesIO(response.content)) as shown:
        assert shown.size == (480, 240)


def test_thumbnail_is_made_once_and_deleted_with_the_file(
    client: TestClient, document: str, uploads: Path, monkeypatch: pytest.MonkeyPatch
):
    file = attach(client, document, "居間.png", picture("PNG")).json()
    first = client.get(thumbnail_url(file), headers=COMPANY)
    assert len(saved_files(uploads)) == 2

    def refuse(*args: Any, **options: Any) -> None:
        raise AssertionError("もう一度作った")

    monkeypatch.setattr(thumbnails, "render_page", refuse)
    assert client.get(thumbnail_url(file), headers=COMPANY).content == first.content

    client.delete(f"/api/companies/me/property-document-files/{file['id']}", headers=COMPANY)
    assert saved_files(uploads) == []


def test_thumbnail_is_not_left_when_the_file_is_removed_while_making_it(
    client: TestClient, document: str, uploads: Path, monkeypatch: pytest.MonkeyPatch
):
    file = attach(client, document, "居間.png", picture("PNG")).json()
    render_page = thumbnails.render_page

    def remove_and_render(*args: Any, **options: Any) -> Any:
        for path in uploads.rglob("*"):
            if path.is_file():
                path.unlink()
        return render_page(*args, **options)

    monkeypatch.setattr(thumbnails, "render_page", remove_and_render)

    client.get(thumbnail_url(file), headers=COMPANY)

    assert saved_files(uploads) == []


def test_broken_file_has_no_thumbnail(client: TestClient, document: str, uploads: Path):
    file = attach(client, document, "壊れた図面.pdf", PDF).json()

    assert client.get(thumbnail_url(file), headers=COMPANY).status_code == 415
    assert saved_files(uploads) == [PDF]
