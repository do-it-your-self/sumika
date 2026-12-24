import asyncio
import json
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr
from sqlalchemy.orm import Session

from app.chat.answering import answer_question
from app.chat.evidence import Evidence, HouseDocument
from app.chat.measurements import describe_measurements
from app.chat.prompt import CITATION_REMINDER
from app.chat.router import collect_evidence, get_ai_client
from app.chat.schemas import ChatQuestion
from app.database import get_session
from app.main import app
from app.settings import settings
from tests.cognito_tokens import login_as
from tests.fake_ai import (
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
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("listed_sample")

CHAT = "/api/scans/sample-house/chat"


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
    """物件の資料が 2 件と、見本の家の測った値。"""
    documents = [
        HouseDocument(id=11, title="設計の資料", body="サッシはアルミと樹脂の複合。"),
        HouseDocument(id=12, title="設備の一覧", body="給湯器は 2020 年に交換。"),
    ]
    found = Evidence(documents, describe_measurements(session, sample.scan))
    app.dependency_overrides[collect_evidence] = lambda: found
    return found


def ask(client: TestClient, **body: Any) -> list[dict[str, Any]]:
    response = client.post(CHAT, json={"question": "窓の幅は？", **body})
    assert response.status_code == 200
    data = [line for line in response.text.splitlines() if line.startswith("data: ")]
    return [json.loads(line.removeprefix("data: ")) for line in data]


def test_answer_tells_what_each_paragraph_is_based_on(
    client: TestClient, ai: FakeAi, evidence: Evidence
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
            "basis": {"type": "document", "document_id": 12, "title": "設備の一覧"},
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
            },
        },
        {"type": "answer_basis", "paragraph": 2, "basis": {"type": "general_knowledge"}},
        {"type": "answer_text", "paragraph": 2, "text": "給湯器の寿命は 10 年ほどです。"},
        {
            "type": "answer_end",
            "answer": "給湯器は2020 年のものです。\n\n幅は約 2.00 m です。"
            "\n\n【一般知識】給湯器の寿命は 10 年ほどです。",
        },
    ]


def test_ai_receives_the_evidence_and_the_conversation_so_far(
    client: TestClient, ai: FakeAi, evidence: Evidence, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "chat_model", "another-model")
    ai.will_answer(text_block("はい。"))

    history = [
        {"question": "窓の幅は？", "answer": "約 2.00 m です。"},
        {"question": "ドアは？", "answer": "分かりません。"},
    ]
    ask(client, question="  高さは？\n", history=history)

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
    assert equipment["title"] == "設備の一覧"
    assert measured["source"]["content"] == [
        {"type": "text", "text": measurement.text} for measurement in evidence.measurements
    ]


def test_house_is_read_from_the_database(client: TestClient, ai: FakeAi, sample: SampleScan):
    ai.will_answer(text_block("0 m です。", citations=[cite_measurements(0, 0, 1)]))

    _, basis, _ = ask(client)

    assert basis["basis"]["name"] == "床の高さ"


def test_database_is_released_before_the_ai_is_asked(
    client: TestClient, ai: FakeAi, sample: SampleScan, session: Session
):
    steps = []

    def get_watched_session() -> Iterator[Session]:
        yield session
        steps.append("DB を閉じた")

    def respond() -> httpx2.Response:
        steps.append("AI に質問した")
        return httpx2.Response(200, content=encode_events([*start_answer(), *end_answer()]))

    app.dependency_overrides[get_session] = get_watched_session
    ai.respond = respond
    ask(client)

    assert steps == ["DB を閉じた", "AI に質問した"]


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
        async for event in answer_question(ai.client(), evidence, question):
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
        pytest.param(
            {"question": "幅は？", "history": [{"question": "高さは？", "answer": "\ud800"}]},
            ["body", "history", 0, "answer"],
            id="lone-surrogate-in-history",
        ),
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


def test_unknown_scan_is_not_found(client: TestClient, ai: FakeAi):
    response = client.post("/api/scans/no-such-house/chat", json={"question": "窓の幅は？"})

    assert response.status_code == 404
    assert ai.requests == []


def test_chat_without_an_api_key_is_unavailable(
    client: TestClient, sample: SampleScan, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "anthropic_api_key", SecretStr(""))

    assert client.post(CHAT, json={"question": "窓の幅は？"}).status_code == 503
