"""資料に添えたファイルを、AI が 1 ページずつ文章にし、チャットの答えに使う。"""

import asyncio
import json
from base64 import b64decode
from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from tempfile import TemporaryDirectory
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai_client import get_ai_client
from app.chat.documents import read_documents
from app.chat.evidence import Evidence
from app.companies.models import Company
from app.document_reading.file_reading import FileReader, get_reading_client
from app.document_reading.page_images import (
    LONGEST_SIDE,
    UnreadableFileError,
    count_pages,
    render_page,
)
from app.main import app
from app.properties.models import Property
from app.property_documents.models import (
    PropertyDocument,
    PropertyDocumentFile,
    PropertyDocumentPage,
)
from app.settings import settings
from app.uploads.storage import LocalFolder, get_upload_storage
from tests.cognito_tokens import login_as
from tests.fake_ai import FakeAi, cite_document, error_event, text_block
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan, save

COMPANY = login_as("company-1", groups=["company"])


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


@pytest.fixture
def document(session: Session, house: Property) -> PropertyDocument:
    now = datetime.now(UTC)
    row = save(
        session,
        PropertyDocument(
            property_id=house.id, title="図面", body_md=None, created_at=now, updated_at=now
        ),
    )
    session.commit()
    return row


@pytest.fixture
def ai(client: TestClient, cognito_keys: None, uploads: Path) -> FakeAi:
    fake = FakeAi()
    app.dependency_overrides[get_reading_client] = fake.client
    return fake


def image(color: str = "red", size: tuple[int, int] = (40, 20), **options: Any) -> bytes:
    content = BytesIO()
    Image.new("RGB", size, color).save(content, "PNG", **options)
    return content.getvalue()


def pdf(*colors: str) -> bytes:
    """1 色ずつ塗ったページの PDF。"""
    pages = [Image.new("RGB", (40, 20), color) for color in colors]
    content = BytesIO()
    pages[0].save(content, "PDF", save_all=True, append_images=pages[1:])
    return content.getvalue()


def attach(client: TestClient, document: PropertyDocument, content: bytes) -> int:
    response = client.post(
        f"/api/companies/me/property-documents/{document.id}/files",
        files={"file": ("図面", content)},
        headers=COMPANY,
    )
    assert response.status_code == 201
    return response.json()["id"]


def answer_with_color(ai: FakeAi, failing: tuple[str, ...] = ()) -> None:
    """見せた画像の色の名前を、ページの文章として返す。"""

    def respond() -> httpx2.Response:
        color = color_of(shown_image(ai.requests[-1]))
        if color in failing:
            return httpx2.Response(400, json=error_event("invalid_request_error"))
        ai.will_answer(text_block(f"# {color}"))
        answered = ai.respond()
        ai.respond = respond
        return answered

    ai.respond = respond


def shown_image(request: dict[str, Any]) -> bytes:
    return b64decode(request["messages"][0]["content"][0]["source"]["data"])


def color_of(content: bytes) -> str:
    with Image.open(BytesIO(content)) as shown:
        assert shown.format == "JPEG"
        red, green, blue = shown.getpixel((shown.width // 2, shown.height // 2))
    return {
        (True, False, False): "red",
        (False, True, False): "lime",
        (False, False, True): "blue",
    }[(red > 128, green > 128, blue > 128)]


def read_pages(session: Session) -> list[tuple[int, int, str]]:
    rows = session.scalars(
        select(PropertyDocumentPage).order_by(
            PropertyDocumentPage.file_id, PropertyDocumentPage.page_number
        )
    )
    return [(row.file_id, row.page_number, row.text) for row in rows]


def test_every_page_of_an_attached_file_is_written_down(
    client: TestClient,
    session: Session,
    document: PropertyDocument,
    ai: FakeAi,
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "document_reader_model", "another-model")
    answer_with_color(ai)

    drawing = attach(client, document, pdf("red", "lime", "blue"))
    photo = attach(client, document, image("lime"))

    assert read_pages(session) == [
        (drawing, 1, "# red"),
        (drawing, 2, "# lime"),
        (drawing, 3, "# blue"),
        (photo, 1, "# lime"),
    ]
    assert {request["model"] for request in ai.requests} == {"another-model"}


def test_only_failed_pages_are_read_again(
    client: TestClient, session: Session, document: PropertyDocument, ai: FakeAi, uploads: Path
):
    answer_with_color(ai, failing=("lime",))
    file_id = attach(client, document, pdf("red", "lime"))
    assert read_pages(session) == [(file_id, 1, "# red")]

    ai.requests.clear()
    answer_with_color(ai)
    read_again(session, ai, uploads, file_id)

    assert [color_of(shown_image(request)) for request in ai.requests] == ["lime"]
    assert read_pages(session) == [(file_id, 1, "# red"), (file_id, 2, "# lime")]


def read_again(session: Session, ai: FakeAi, folder: Path, file_id: int) -> None:
    def open_session() -> Session:
        return Session(session.connection(), join_transaction_mode="create_savepoint")

    asyncio.run(FileReader(ai.client(), LocalFolder(folder), open_session).read(file_id))


def test_unreadable_answers_and_files_leave_nothing(
    client: TestClient, session: Session, document: PropertyDocument, ai: FakeAi
):
    """読めなくても、ファイルは資料に残る。"""
    ai.will_answer(text_block("断ります。"), stop_reason="refusal")
    attach(client, document, image())
    ai.will_answer(text_block(" "))
    attach(client, document, image())
    asked = len(ai.requests)
    attach(client, document, b"%PDF-1.7\n...")
    attach(client, document, b"\x89PNG\r\n\x1a\n...")
    app.dependency_overrides[get_reading_client] = lambda: None
    attach(client, document, image())

    assert len(ai.requests) == asked == 2
    assert read_pages(session) == []
    assert session.scalar(select(func.count()).select_from(PropertyDocumentFile)) == 5


def test_file_in_another_storage_or_already_removed_is_not_read(
    client: TestClient, session: Session, document: PropertyDocument, ai: FakeAi, uploads: Path
):
    app.dependency_overrides[get_reading_client] = lambda: None
    file_id = attach(client, document, image())

    with TemporaryDirectory() as another:
        read_again(session, ai, Path(another), file_id)
    read_again(session, ai, uploads, file_id + 1)

    assert ai.requests == []


def test_file_removed_while_it_is_read_is_not_saved(
    client: TestClient, session: Session, document: PropertyDocument, ai: FakeAi
):
    def remove_and_answer() -> httpx2.Response:
        session.delete(session.scalars(select(PropertyDocumentFile)).one())
        session.commit()
        ai.will_answer(text_block("# 図面"))
        return ai.respond()

    ai.respond = remove_and_answer
    attach(client, document, image())

    assert read_pages(session) == []


def test_pages_are_removed_with_the_file(
    client: TestClient, session: Session, document: PropertyDocument, ai: FakeAi
):
    answer_with_color(ai)
    first, _ = attach(client, document, image("red")), attach(client, document, image("blue"))

    client.delete(f"/api/companies/me/property-document-files/{first}", headers=COMPANY)
    assert [text for _, _, text in read_pages(session)] == ["# blue"]
    client.delete(f"/api/companies/me/property-documents/{document.id}", headers=COMPANY)
    assert read_pages(session) == []


def test_pages_become_evidence_of_the_chat(
    client: TestClient,
    session: Session,
    house: Property,
    document: PropertyDocument,
    ai: FakeAi,
):
    answer_with_color(ai)
    attach(client, document, image("red"))
    attach(client, document, pdf("lime", "blue"))
    session.expire_all()
    document.body_md = "本文"
    session.commit()

    documents = read_documents(session, house, can_open_files=False)

    assert [part.body for part in documents] == ["本文", "# red", "# lime", "# blue"]
    pages = [part.page.id for part in documents[1:]]
    assert [part.number for part in documents] == [
        str(document.id),
        *(f"{document.id}-{page}" for page in pages),
    ]
    blocks = Evidence(documents, []).as_blocks()
    assert blocks[0]["context"] == f"資料 {document.id}"
    assert blocks[3]["context"] == (
        f"資料 {document.id}-{pages[2]}。"
        "資料に添えた 2 つ目のファイルの、2 ページ目を文章にしたもの"
    )
    # 内見する人にも出すので、題名だけにする。ファイルの名前は、AI にも渡さない
    assert {part.basis.model_dump_json() for part in documents} == {
        f'{{"type":"document","document_id":{document.id},"title":"図面","page":null}}'
    }


@pytest.mark.parametrize(
    ("viewer", "can_open"),
    [
        (login_as("person-1"), False),
        (COMPANY, True),
        (login_as("company-2", groups=["company"]), False),
        # 会社のグループから外れた人
        (login_as("company-1"), False),
    ],
)
def test_only_the_owner_is_told_which_page_the_answer_is_based_on(
    client: TestClient,
    session: Session,
    house: Property,
    document: PropertyDocument,
    ai: FakeAi,
    viewer: dict[str, str],
    can_open: bool,
):
    """答えは、だれにも同じように返す。"""
    answer_with_color(ai)
    attach(client, document, pdf("red", "blue"))
    attach(client, document, image("lime"))
    chat = FakeAi()
    app.dependency_overrides[get_ai_client] = chat.client
    pages = [page.id for page in document.files[0].pages + document.files[1].pages]
    mark = f"【資料 {document.id}-{pages[1]}】"
    chat.will_answer(
        text_block(mark[:7], mark[7:] + "青です。", citations=[cite_document(1)]),
        text_block("\n\n緑です。", citations=[cite_document(2)]),
    )

    response = client.post(
        f"/api/properties/{house.id}/chat", json={"question": "色は？"}, headers=viewer
    )

    given = chat.requests[0]["messages"][0]["content"][:3]
    assert [block["source"]["data"] for block in given] == ["# red", "# blue", "# lime"]
    lines = [line for line in response.text.splitlines() if line.startswith("data: ")]
    events = [json.loads(line.removeprefix("data: ")) for line in lines]
    bases = [event["basis"] for event in events if event["type"] == "answer_basis"]
    assert [(basis["document_id"], basis["title"]) for basis in bases] == [
        (document.id, "図面")
    ] * 2
    shown = [None, None]
    if can_open:
        shown = [
            {"page_id": pages[1], "file_name": "図面", "page_number": 2},
            {"page_id": pages[2], "file_name": "図面", "page_number": None},
        ]
    assert [basis["page"] for basis in bases] == shown


def test_only_the_owner_can_see_the_page(
    client: TestClient, session: Session, document: PropertyDocument, ai: FakeAi
):
    answer_with_color(ai)
    attach(client, document, pdf("red", "blue"))
    [_, second] = document.files[0].pages
    url = f"/api/companies/me/property-document-pages/{second.id}/image"

    response = client.get(url, headers=COMPANY)

    assert response.status_code == 200
    assert response.headers["content-type"] == "image/jpeg"
    assert response.headers["cache-control"] == "no-store"
    assert color_of(response.content) == "blue"
    for viewer, status in (
        (login_as("company-2", groups=["company"]), 404),
        (login_as("person-1"), 403),
        ({}, 401),
    ):
        assert client.get(url, headers=viewer).status_code == status
    with TemporaryDirectory() as another:
        app.dependency_overrides[get_upload_storage] = lambda: LocalFolder(Path(another))
        assert client.get(url, headers=COMPANY).status_code == 501


@pytest.mark.parametrize(
    ("content", "content_type"),
    [
        (image(size=(4000, 2000)), "image/png"),
        (pdf("red"), "application/pdf"),
    ],
)
def test_page_is_shown_as_large_as_the_ai_can_see(content: bytes, content_type: str):
    assert count_pages(content, content_type) == 1

    with Image.open(BytesIO(render_page(content, content_type, 1).jpeg)) as shown:
        assert shown.size == (LONGEST_SIDE, LONGEST_SIDE // 2)


def test_photo_is_shown_upright():
    exif = Image.Exif()
    # 右に 90 度回して見る
    exif[0x0112] = 6

    with Image.open(BytesIO(render_page(image(exif=exif), "image/png", 1).jpeg)) as shown:
        assert shown.size == (20, 40)


def test_transparent_image_is_shown_on_white():
    content = BytesIO()
    Image.new("RGBA", (10, 10), (0, 0, 0, 0)).save(content, "PNG")

    with Image.open(BytesIO(render_page(content.getvalue(), "image/png", 1).jpeg)) as shown:
        assert shown.getpixel((5, 5)) == (255, 255, 255)


def test_broken_files_are_told():
    with pytest.raises(UnreadableFileError):
        count_pages(b"%PDF-1.7\n...", "application/pdf")
    with pytest.raises(UnreadableFileError):
        render_page(b"\x89PNG\r\n\x1a\n...", "image/png", 1)
