import asyncio
import json
import threading
from base64 import b64encode
from collections.abc import AsyncIterator, Callable, Iterator
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai_client import get_ai_client
from app.chat.answering import answer_question
from app.chat.evidence import Evidence, HouseDocument
from app.chat.measurements import describe_measurements
from app.chat.prompt import CITATION_REMINDER
from app.chat.router import collect_evidence
from app.chat.schemas import ChatQuestion
from app.companies.models import Company
from app.conversations.models import Conversation, Message
from app.database import get_session
from app.main import app
from app.properties.models import Property
from app.property_documents.models import PropertyDocument
from app.rooms.models import Room
from app.settings import settings
from app.users.current_user import find_or_create_user
from tests.cognito_tokens import login_as
from tests.fake_ai import (
    Event,
    FakeAi,
    cite_document,
    cite_measurements,
    encode_events,
    end_answer,
    error_event,
    number_blocks,
    start_answer,
    text_block,
)
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan, save, save_sample_scan

pytestmark = pytest.mark.usefixtures("house")

PROPERTY_ID = 7
CHAT = f"/api/properties/{PROPERTY_ID}/chat"

# 中身は読まれないので、JPEG だと分かる先頭だけを持つ
PICTURE = b"\xff\xd8\xff\xe0"


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    """見本の家を見せる、掲載中の物件。"""
    return save_property(session, owner, [property_scan(session, sample.scan)], id=PROPERTY_ID)


def save_document(
    session: Session, house: Property, title: str, body_md: str | None
) -> PropertyDocument:
    now = datetime.now(UTC)
    document = PropertyDocument(
        property_id=house.id, title=title, body_md=body_md, created_at=now, updated_at=now
    )
    return save(session, document)


@pytest.fixture
def client(client: TestClient, cognito_keys: None) -> TestClient:
    """チャットを使える、ログインした人。"""
    client.headers.update(login_as("person-1"))
    return client


@pytest.fixture
def ai(client: TestClient) -> FakeAi:
    fake = FakeAi()
    app.dependency_overrides[get_ai_client] = fake.client
    return fake


@pytest.fixture
def evidence(client: TestClient, session: Session, sample: SampleScan) -> Evidence:
    """物件の資料が 2 件と、見本の家の窓とドアの一覧。"""
    documents = [
        HouseDocument(id=11, title="設計の資料", body="サッシはアルミと樹脂の複合。"),
        HouseDocument(id=12, title="設備の一覧", body="給湯器は 2020 年に交換。"),
    ]
    found = Evidence(documents, describe_measurements(session, sample.scan))
    app.dependency_overrides[collect_evidence] = lambda: found
    return found


@pytest.fixture
def earlier(session: Session) -> Callable[[list[tuple[str, str]]], None]:
    """前の質問と答えを、person-1 の会話に残す。"""

    def keep(turns: list[tuple[str, str]]) -> None:
        now = datetime.now(UTC)
        conversation = Conversation(
            user_id=find_or_create_user("person-1", session).id,
            property_id=PROPERTY_ID,
            started_at=now,
        )
        session.add(conversation)
        session.flush()
        for question, answer in turns:
            for role, body in (("user", question), ("assistant", answer)):
                session.add(
                    Message(conversation_id=conversation.id, role=role, body=body, created_at=now)
                )
                session.flush()
        session.commit()

    return keep


def ask(client: TestClient, **body: Any) -> list[dict[str, Any]]:
    response = client.post(CHAT, json={"question": "窓の幅は？", **body})
    assert response.status_code == 200
    data = [line for line in response.text.splitlines() if line.startswith("data: ")]
    return [json.loads(line.removeprefix("data: ")) for line in data]


def test_answer_tells_what_each_paragraph_is_based_on(
    client: TestClient, ai: FakeAi, evidence: Evidence, sample: SampleScan
):
    width = [measurement.basis.name for measurement in evidence.measurements].index("窓の幅")
    ai.will_answer(
        text_block("給湯器は", "2020 年のものです。", citations=[cite_document(1)]),
        text_block("\n\n幅は約 2.00 m です。", citations=[cite_measurements(2, width, width + 1)]),
        text_block("\n\n【一般", "知識】給湯器の寿命は 10 年ほどです。"),
    )

    assert ask(client) == [
        {"type": "answer_text", "paragraph": 0, "text": "給湯器は"},
        {"type": "answer_text", "paragraph": 0, "text": "2020 年のものです。"},
        {
            "type": "answer_basis",
            "paragraph": 0,
            "basis": {
                "type": "document",
                "document_id": 12,
                "title": "設備の一覧",
                "page": None,
            },
        },
        {"type": "answer_text", "paragraph": 1, "text": "幅は約 2.00 m です。"},
        {
            "type": "answer_basis",
            "paragraph": 1,
            "basis": {
                "type": "fact",
                "fact_id": evidence.measurements[width].basis.fact_id,
                "name": "窓の幅",
                "source": "measured_3dgs",
                "objects": [{"object_id": sample.window.id, "name": "窓 1"}],
            },
        },
        {"type": "answer_basis", "paragraph": 2, "basis": {"type": "general_knowledge"}},
        {"type": "answer_text", "paragraph": 2, "text": "給湯器の寿命は 10 年ほどです。"},
        {
            "type": "answer_end",
            "answer": "給湯器は2020 年のものです。\n\n幅は約 2.00 m です。"
            "\n\n【一般知識】給湯器の寿命は 10 年ほどです。",
            "suggests_inquiry": False,
        },
    ]


@pytest.mark.parametrize(
    ("block", "suggested"),
    [
        (text_block("この案内ではお答えできません。"), False),
        (text_block("【担当者へ】"), True),
        (text_block("【資料 11】樹脂です。\n\n【担当者へ】色は分かりません。"), True),
        (text_block("【一般知識】断熱に効くガラスです。"), True),
        (text_block("【画面】木に見えます。"), True),
        (text_block("【一般知識】断熱に効きます。\n\n【資料 11】樹脂との複合です。"), False),
        (text_block("約 2 m です。", citations=[cite_measurements(2, 0, 1)]), False),
    ],
)
def test_inquiry_is_suggested_for_general_knowledge_and_what_is_left_to_staff(
    client: TestClient, ai: FakeAi, evidence: Evidence, block: list[Event], suggested: bool
):
    ai.will_answer(block)

    assert ask(client)[-1]["suggests_inquiry"] is suggested


def test_answer_left_to_staff_is_replaced_before_any_of_it_is_shown(
    client: TestClient, ai: FakeAi, evidence: Evidence, session: Session
):
    ai.will_answer(
        text_block("【担当", "者へ】日取りは", "分かりません。", citations=[cite_document(0)]),
        text_block("\n\n【資料 12】別の話です。"),
    )

    *shown, end = ask(client)

    text = "この質問にはお答えできません"
    assert shown == [{"type": "answer_text", "paragraph": 0, "text": text}]
    assert end["suggests_inquiry"] is True
    saved = session.scalars(select(Message).where(Message.role == "assistant")).one()
    assert saved.paragraphs == [{"text": text, "bases": []}]


def test_ai_receives_the_evidence_and_the_conversation_so_far(
    client: TestClient,
    ai: FakeAi,
    evidence: Evidence,
    earlier: Callable[[list[tuple[str, str]]], None],
    monkeypatch: pytest.MonkeyPatch,
):
    monkeypatch.setattr(settings, "chat_model", "another-model")
    ai.will_answer(text_block("はい。"))

    earlier([("窓の幅は？", "約 2.00 m です。"), ("ドアは？", "分かりません。")])
    ask(client, question="  高さは？\n")

    [request] = ai.requests
    assert request["model"] == "another-model"
    first, *later = request["messages"]
    assert [
        (message["role"], [block["text"] for block in message["content"]]) for message in later
    ] == [
        ("assistant", ["約 2.00 m です。"]),
        ("user", ["ドアは？"]),
        ("assistant", ["分かりません。"]),
        ("user", ["高さは？", CITATION_REMINDER]),
    ]

    # 根拠は、最初の質問の前に 1 度だけ置く
    design, equipment, measured, question = first["content"]
    assert question["text"] == "窓の幅は？"
    assert (design["title"], design["source"]["data"]) == (
        "設計の資料",
        "サッシはアルミと樹脂の複合。",
    )
    assert (equipment["title"], equipment["context"]) == ("設備の一覧", "資料 12")
    assert measured["source"]["content"] == [
        {"type": "text", "text": measurement.text} for measurement in evidence.measurements
    ]
    # これが無いと、AI は、文ごとの根拠を示さない
    assert [document["citations"] for document in (design, equipment, measured)] == [
        {"enabled": True}
    ] * 3


def test_house_is_read_from_the_database(client: TestClient, ai: FakeAi, sample: SampleScan):
    ai.will_answer(text_block("0 m です。", citations=[cite_measurements(0, 0, 1)]))

    _, basis, *_ = ask(client)

    assert basis["basis"]["name"] == "窓の幅"


def test_answer_is_based_on_the_documents_of_the_property(
    client: TestClient, ai: FakeAi, session: Session, house: Property, sample: SampleScan
):
    """同じ家を見せるほかの物件の資料と、本文の無い資料は使わない。"""
    neighbor = save_property(
        session, session.get_one(Company, house.company_id), [property_scan(session, sample.scan)]
    )
    save_document(session, neighbor, "ほかの物件の資料", "ほかの物件の本文")
    save_document(session, house, "図面だけの資料", None)
    save_document(session, house, "空の資料", " \n")
    reason = save_document(session, house, "設計の理由", "# 梁\n見せる仕上げにした。")
    ai.will_answer(text_block("見せる仕上げです。", citations=[cite_document(0)]))

    _, basis, *_ = ask(client)

    assert basis["basis"] == {
        "type": "document",
        "document_id": reason.id,
        "title": "設計の理由",
        "page": None,
    }
    given = [block for block in ai.requests[0]["messages"][0]["content"] if "title" in block]
    assert [block["title"] for block in given] == [
        "設計の理由",
        "窓とドアの一覧と、会社が描いた部屋",
    ]
    assert given[0]["source"]["data"] == "# 梁\n見せる仕上げにした。"


def test_answer_is_based_on_the_rooms_drawn_by_the_company(
    client: TestClient, ai: FakeAi, session: Session, house: Property
):
    outline = [[0, 0], [2, 0], [2, 2]]
    [shown] = house.scans
    save(session, Room(property_scan_id=shown.id, name="台所", floor_height_m=0, outline=outline))
    ai.will_answer(text_block("台所があります。", citations=[cite_measurements(0, 3, 4)]))

    _, basis, *_ = ask(client)

    given = ai.requests[0]["messages"][0]["content"][0]
    assert given["source"]["content"][3]["text"] == "1 階の部屋は、台所"
    assert basis["basis"] == {"type": "room", "objects": []}


def test_long_documents_are_narrowed_down_to_the_question(
    client: TestClient, ai: FakeAi, session: Session, house: Property
):
    body = "# 梁\n" + "見せる仕上げ。" * 3000 + "\n# 給湯器\n2020 年に交換。"
    long = save_document(session, house, "設計の資料", body)
    ai.will_suggest([], [])
    ai.will_answer(text_block("2020 年です。", citations=[cite_document(0)]))

    _, basis, *_ = ask(client, question="給湯器は？")

    given = ai.requests[0]["messages"][0]["content"][0]
    assert given["source"]["data"] == "# 給湯器\n2020 年に交換。"
    assert basis["basis"]["document_id"] == long.id


def circle_screen(*object_ids: int | None, picture: bytes = PICTURE) -> dict[str, Any]:
    line = [[-0.1, 0.2], [0.1, 0.2], [0, 0.3]]
    return {
        "circles": [{"line": line, "object_id": object_id} for object_id in object_ids],
        "picture": b64encode(picture).decode(),
    }


def test_ai_sees_the_circled_screen_and_the_names_of_the_objects(
    client: TestClient,
    ai: FakeAi,
    sample: SampleScan,
    earlier: Callable[[list[tuple[str, str]]], None],
):
    """窓は、測った値と同じ名前で呼ぶ。物でない所には、名前が無い。"""
    ai.will_answer(text_block("【画面】白い窓です。"))

    earlier([("窓の幅は？", "約 2.00 m です。")])
    basis, *_ = ask(
        client,
        question="これは何？",
        screen=circle_screen(sample.window.id, None),
    )

    assert basis["basis"] == {"type": "screen"}
    [request] = ai.requests
    label, picture, names, question, reminder = request["messages"][-1]["content"]
    assert picture["source"] == {
        "type": "base64",
        "media_type": "image/jpeg",
        "data": b64encode(PICTURE).decode(),
    }
    assert names["text"].endswith("：窓 1")
    assert (question["text"], reminder["text"]) == ("これは何？", CITATION_REMINDER)
    assert "窓 1 の幅" in json.dumps(request["messages"][0], ensure_ascii=False)


def test_circled_wall_has_no_name(client: TestClient, ai: FakeAi, sample: SampleScan):
    ai.will_answer(text_block("【画面】白い壁です。"))

    ask(client, screen=circle_screen(None))

    types = [block["type"] for block in ai.requests[0]["messages"][0]["content"]]
    assert types == ["document", "text", "image", "text", "text"]


def test_object_of_another_house_cannot_be_circled(
    client: TestClient, ai: FakeAi, session: Session, sample: SampleScan, image_dir: Path
):
    another = save_sample_scan(session, "another-house", image_dir)

    for object_id in (another.window.id, 0):
        body = {"question": "これは？", "screen": circle_screen(sample.window.id, object_id)}
        assert client.post(CHAT, json=body).status_code == 404
    assert ai.requests == []


@pytest.mark.parametrize(
    ("picture", "status"), [(b"\x89PNG\r\n\x1a\n", 415), (PICTURE + b"0" * 4_000_000, 413)]
)
def test_picture_that_cannot_be_sent_is_refused(
    client: TestClient, ai: FakeAi, sample: SampleScan, picture: bytes, status: int
):
    body = {"question": "これは？", "screen": circle_screen(None, picture=picture)}

    assert client.post(CHAT, json=body).status_code == status
    assert ai.requests == []


def test_document_is_told_even_when_the_ai_forgets_to_cite(
    client: TestClient, ai: FakeAi, evidence: Evidence
):
    ai.will_answer(text_block("【資料", " 12】2020 年に交換しています。"))

    *answer, end = ask(client)

    assert [*answer, end] == [
        {
            "type": "answer_basis",
            "paragraph": 0,
            "basis": {
                "type": "document",
                "document_id": 12,
                "title": "設備の一覧",
                "page": None,
            },
        },
        {"type": "answer_text", "paragraph": 0, "text": "2020 年に交換しています。"},
        # 続けて質問するときに、AI が自分の書き方を見られるように、印を残す
        {
            "type": "answer_end",
            "answer": "【資料 12】2020 年に交換しています。",
            "suggests_inquiry": False,
        },
    ]


def test_long_title_does_not_stop_the_chat(
    client: TestClient, ai: FakeAi, session: Session, house: Property
):
    """AI に渡す題名だけを短くし、画面には、書いたとおりの題名を返す。"""
    save_document(session, house, "あ" * 501, "見せる仕上げにした。")
    ai.will_answer(text_block("見せる仕上げです。", citations=[cite_document(0)]))

    _, basis, *_ = ask(client)

    assert ai.requests[0]["messages"][0]["content"][0]["title"] == "あ" * 500
    assert basis["basis"]["title"] == "あ" * 501


def test_measurements_are_of_the_scan_shown_first(
    client: TestClient,
    ai: FakeAi,
    session: Session,
    house: Property,
    image_dir: Path,
):
    another = save_sample_scan(session, "another-house", image_dir)
    house.scans[0].is_default = False
    house.scans.append(property_scan(session, another.scan))
    session.commit()
    ai.will_answer(text_block("0 m です。", citations=[cite_measurements(0, 0, 1)]))

    _, basis, *_ = ask(client)

    shown = describe_measurements(session, another.scan)[0]
    assert basis["basis"]["fact_id"] == shown.basis.fact_id


@pytest.mark.parametrize(
    ("published", "viewer", "status"),
    [
        (True, login_as("person-1"), 200),
        (True, login_as("company-2", groups=["company"]), 200),
        (False, login_as("company-1", groups=["company"]), 200),
        (False, login_as("company-2", groups=["company"]), 404),
        (False, login_as("person-1"), 404),
    ],
)
def test_only_people_who_can_see_the_property_can_ask(
    client: TestClient,
    ai: FakeAi,
    session: Session,
    house: Property,
    published: bool,
    viewer: dict[str, str],
    status: int,
):
    save_document(session, house, "設計の理由", "見せる仕上げにした。")
    house.published = published
    session.commit()
    ai.will_answer(text_block("はい。"))

    response = client.post(CHAT, json={"question": "梁は？"}, headers=viewer)

    assert response.status_code == status
    assert bool(ai.requests) == (status == 200)


def test_database_is_released_while_the_ai_is_writing(
    client: TestClient, ai: FakeAi, session: Session
):
    released = threading.Event()
    released_while_writing = []

    def get_watched_session() -> Iterator[Session]:
        yield session
        released.set()

    async def write_until_released() -> AsyncIterator[bytes]:
        yield encode_events(start_answer())
        # DB を閉じるのと AI への質問は同時に進むので、閉じるのを待ってから、残りを書く
        released_while_writing.append(await asyncio.to_thread(released.wait, 5))
        yield encode_events(end_answer())

    app.dependency_overrides[get_session] = get_watched_session
    ai.respond = lambda: httpx2.Response(200, content=write_until_released())
    ask(client)

    assert released_while_writing == [True]


def test_answer_is_returned_while_the_ai_is_still_writing(evidence: Evidence):
    received = []
    received_before_the_rest = []

    async def write_slowly() -> AsyncIterator[bytes]:
        yield encode_events([*start_answer(), *number_blocks([text_block("幅は")])])
        received_before_the_rest.extend(received)
        yield encode_events([*number_blocks([text_block("約 2 m です。")]), *end_answer()])

    async def receive() -> None:
        ai = FakeAi()
        ai.respond = lambda: httpx2.Response(200, content=write_slowly())
        question = ChatQuestion(question="窓の幅は？")
        async for event in answer_question(ai.client(), evidence, question, [], []):
            received.append(event.type)

    asyncio.run(receive())

    assert received_before_the_rest == ["answer_text"]
    assert received == ["answer_text", "answer_text", "answer_end"]


@pytest.mark.parametrize(
    ("status", "error", "reason"),
    [
        (429, "rate_limit_error", "busy"),
        (500, "api_error", "busy"),
        (529, "overloaded_error", "busy"),
        (400, "invalid_request_error", "unavailable"),
        (401, "authentication_error", "unavailable"),
        (402, "billing_error", "unavailable"),
    ],
)
def test_failure_of_the_ai_is_told(
    client: TestClient, ai: FakeAi, sample: SampleScan, status: int, error: str, reason: str
):
    ai.will_fail(status, error)

    assert ask(client) == [{"type": "answer_failure", "reason": reason}]


@pytest.mark.parametrize(
    ("status", "reason"), [(408, "busy"), (429, "busy"), (502, "busy"), (403, "unavailable")]
)
def test_failure_of_a_server_on_the_way_is_told(
    client: TestClient, ai: FakeAi, sample: SampleScan, status: int, reason: str
):
    """途中のサーバーは、AI の API と違う形でエラーを返す。"""
    ai.respond = lambda: httpx2.Response(status, text="<h1>Error</h1>")

    assert ask(client) == [{"type": "answer_failure", "reason": reason}]


def test_unreachable_ai_is_told(client: TestClient, ai: FakeAi, sample: SampleScan):
    def respond() -> httpx2.Response:
        raise httpx2.ConnectError("つながらない")

    ai.respond = respond

    assert ask(client) == [{"type": "answer_failure", "reason": "busy"}]


def test_failure_in_the_middle_of_an_answer_is_told(
    client: TestClient, ai: FakeAi, sample: SampleScan
):
    ai.will_send(
        [*start_answer(), *number_blocks([text_block("幅は")]), error_event("overloaded_error")]
    )

    assert ask(client) == [
        {"type": "answer_text", "paragraph": 0, "text": "幅は"},
        {"type": "answer_failure", "reason": "busy"},
    ]


@pytest.mark.parametrize(
    ("text", "stop_reason", "reason"),
    [
        ("幅は", "refusal", "refused"),
        ("幅は", "max_tokens", "too_long"),
        ("\n", "end_turn", "busy"),
    ],
)
def test_answer_without_an_end_is_told(
    client: TestClient, ai: FakeAi, sample: SampleScan, text: str, stop_reason: str, reason: str
):
    ai.will_answer(text_block(text), stop_reason=stop_reason)

    assert ask(client)[-1] == {"type": "answer_failure", "reason": reason}


@pytest.mark.parametrize(
    ("body", "loc"),
    [
        pytest.param({"question": " \n"}, ["body", "question"], id="empty"),
        pytest.param({"question": "あ" * 1001}, ["body", "question"], id="too-long"),
        pytest.param({"question": "幅は\ud800"}, ["body", "question"], id="lone-surrogate"),
        pytest.param({"question": "幅は\0"}, ["body", "question"], id="nul"),
    ],
)
def test_invalid_question_is_refused_before_asking_the_ai(
    client: TestClient, ai: FakeAi, sample: SampleScan, body: dict[str, Any], loc: list[str | int]
):
    headers = {"Content-Type": "application/json"}
    response = client.post(CHAT, content=json.dumps(body), headers=headers)

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [loc]
    assert ai.requests == []


@pytest.mark.parametrize(
    ("limit", "sent"),
    [
        pytest.param(None, range(2, 12), id="default"),
        pytest.param(3, range(9, 12), id="fewer"),
        pytest.param(0, range(0), id="none"),
        pytest.param(20, range(12), id="more-than-the-conversation"),
    ],
)
def test_only_the_latest_turns_are_sent_to_the_ai(
    client: TestClient,
    ai: FakeAi,
    evidence: Evidence,
    earlier: Callable[[list[tuple[str, str]]], None],
    monkeypatch: pytest.MonkeyPatch,
    limit: int | None,
    sent: range,
):
    if limit is not None:
        monkeypatch.setattr(settings, "chat_history_turns", limit)
    ai.will_answer(text_block("はい。"))

    earlier([(f"質問 {n}", f"答え {n}") for n in range(12)])
    ask(client)

    [request] = ai.requests
    texts = [
        block["text"]
        for message in request["messages"]
        for block in message["content"]
        if block["type"] == "text"
    ]
    earlier = [text for n in sent for text in (f"質問 {n}", f"答え {n}")]
    assert texts == [*earlier, "窓の幅は？", CITATION_REMINDER]
    # 送る会話を減らしても、根拠の文書は最初に置く
    assert request["messages"][0]["content"][0]["type"] == "document"


def test_broken_text_from_the_ai_is_not_reported_as_an_invalid_question(
    ai: FakeAi, sample: SampleScan
):
    """AI の答えにサロゲート文字が入っていたら、入力エラーにはせず、答えの終わりを送らずに切る。"""
    ai.will_answer(text_block("幅は", "\ud800"))

    client = TestClient(app, headers=login_as("person-1"), raise_server_exceptions=False)
    assert ask(client) == []


def test_only_logged_in_people_can_ask(client: TestClient, ai: FakeAi, sample: SampleScan):
    del client.headers["Authorization"]

    assert client.post(CHAT, json={"question": "窓の幅は？"}).status_code == 401
    assert ai.requests == []


def test_unknown_property_is_not_found(client: TestClient, ai: FakeAi):
    response = client.post("/api/properties/0/chat", json={"question": "窓の幅は？"})

    assert response.status_code == 404
    assert ai.requests == []


def test_chat_without_an_api_key_is_unavailable(
    client: TestClient, sample: SampleScan, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "anthropic_api_key", SecretStr(""))

    assert client.post(CHAT, json={"question": "窓の幅は？"}).status_code == 503
