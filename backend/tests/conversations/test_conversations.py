"""チャットの質問と答えが残り、本人だけが新しいほうから読めること。"""

import json
from base64 import b64encode
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.ai_client import get_ai_client
from app.chat.measurements import describe_measurements
from app.companies.models import Company
from app.conversations.models import Conversation, Message
from app.main import app
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.fake_ai import FakeAi, cite_measurements, text_block
from tests.sample_property import property_scan, save_property
from tests.sample_scan import SampleScan

PERSON = login_as("person-1")
OTHER_PERSON = login_as("person-2")
OWNER = login_as("company-1", groups=["company"])


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)], name="見本の家")


@pytest.fixture
def ai(client: TestClient, cognito_keys: None) -> FakeAi:
    fake = FakeAi()
    app.dependency_overrides[get_ai_client] = fake.client
    fake.will_answer(text_block("はい。"))
    return fake


def ask(
    client: TestClient,
    house: Property,
    person: dict[str, str] = PERSON,
    question: str = "窓の幅は？",
    viewpoint: dict[str, float] | None = None,
    screen: dict[str, Any] | None = None,
) -> list[dict[str, Any]]:
    response = client.post(
        f"/api/properties/{house.id}/chat",
        json={"question": question, "viewpoint": viewpoint, "screen": screen},
        headers=person,
    )
    assert response.status_code == 200
    lines = [line for line in response.text.splitlines() if line.startswith("data: ")]
    return [json.loads(line.removeprefix("data: ")) for line in lines]


def read_page(
    client: TestClient, house: Property, person: dict[str, str] = PERSON, **params: int
) -> dict[str, Any]:
    response = client.get(
        f"/api/properties/{house.id}/chat-messages", params=params, headers=person
    )
    assert response.status_code == 200
    return response.json()


def bodies(page: dict[str, Any]) -> list[str]:
    return [message["body"] for message in page["messages"] if message["role"] == "user"]


def test_answer_can_be_read_again_with_what_it_is_based_on(
    client: TestClient, ai: FakeAi, house: Property, session: Session, sample: SampleScan
):
    names = [found.basis.name for found in describe_measurements(session, sample.scan)]
    width = names.index("窓の幅")
    ai.will_answer(
        text_block("幅は", "2 m です。", citations=[cite_measurements(0, width, width + 1)]),
        text_block("\n\n【一般知識】窓の幅は家ごとに違います。"),
    )
    _, _, basis, *_ = ask(client, house, question="  窓の幅は？ ")

    page = read_page(client, house)

    question, answer = page["messages"]
    assert (question["role"], question["body"]) == ("user", "窓の幅は？")
    assert answer["role"] == "assistant"
    assert basis["basis"]["objects"]
    assert answer["paragraphs"] == [
        {"text": "幅は2 m です。", "bases": [basis["basis"]]},
        {"text": "窓の幅は家ごとに違います。", "bases": [{"type": "general_knowledge"}]},
    ]
    assert page["has_earlier"] is False


def test_messages_have_the_times_they_were_asked_and_answered(
    client: TestClient, ai: FakeAi, house: Property
):
    before = datetime.now(UTC)
    ask(client, house)
    after = datetime.now(UTC)

    question, answer = read_page(client, house)["messages"]

    asked_at = datetime.fromisoformat(question["created_at"])
    answered_at = datetime.fromisoformat(answer["created_at"])
    assert before <= asked_at <= answered_at <= after


def test_messages_are_read_five_at_a_time_from_the_newest(
    client: TestClient, ai: FakeAi, house: Property
):
    for number in range(4):
        ask(client, house, question=f"質問 {number}")

    newest = read_page(client, house)
    older = read_page(client, house, before=newest["messages"][0]["id"])

    assert [message["role"] for message in newest["messages"]] == [
        "assistant",
        "user",
        "assistant",
        "user",
        "assistant",
    ]
    assert (bodies(newest), newest["has_earlier"]) == (["質問 2", "質問 3"], True)
    assert (bodies(older), len(older["messages"]), older["has_earlier"]) == (
        ["質問 0", "質問 1"],
        3,
        False,
    )


def test_questions_about_a_property_are_one_conversation(
    client: TestClient, ai: FakeAi, house: Property, session: Session
):
    ask(client, house, question="窓の幅は？")
    ask(client, house, question="高さは？")

    assert session.scalar(select(func.count()).select_from(Conversation)) == 1


def test_messages_of_separate_conversations_are_read_together(
    client: TestClient, ai: FakeAi, house: Property, session: Session
):
    """前は、画面を開くたびに別の会話になっていた。"""
    ask(client, house, question="窓の幅は？")
    old = session.scalars(select(Conversation)).one()
    newer = Conversation(user_id=old.user_id, property_id=house.id, started_at=old.started_at)
    session.add(newer)
    session.commit()

    ask(client, house, question="高さは？")

    assert bodies(read_page(client, house)) == ["窓の幅は？", "高さは？"]
    last = session.scalars(select(Message).order_by(Message.id.desc())).first()
    assert last.conversation_id == newer.id


def test_circled_places_are_kept_without_the_picture(
    client: TestClient, ai: FakeAi, house: Property, session: Session, sample: SampleScan
):
    line = [[-0.1, 0.2], [0.1, 0.2]]
    screen = {
        "circles": [
            {"line": line, "object_id": sample.window.id},
            {"line": line, "object_id": None},
        ],
        "picture": b64encode(b"\xff\xd8\xff\xe0").decode(),
    }
    ask(client, house, screen=screen)
    ask(client, house)

    messages = read_page(client, house)["messages"]

    assert [message["circled"] for message in messages if message["role"] == "user"] == [
        [
            {"line": line, "object": {"object_id": sample.window.id, "name": "窓 1"}},
            {"line": line, "object": None},
        ],
        None,
    ]
    assert all(
        screen["picture"] not in message.body for message in session.scalars(select(Message))
    )


def test_viewpoint_that_is_not_a_place_is_refused(client: TestClient, ai: FakeAi, house: Property):
    # JSON では、無限大になる数も書ける
    viewpoint = '{"x": 1e999, "y": 0, "z": 0, "yaw": 0, "pitch": 0}'
    response = client.post(
        f"/api/properties/{house.id}/chat",
        content=f'{{"question": "幅は？", "viewpoint": {viewpoint}}}',
        headers=PERSON | {"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert ai.requests == []


def test_only_the_person_who_asked_can_read_the_messages(
    client: TestClient, ai: FakeAi, house: Property
):
    """物件を持つ会社も、ほかの人の質問は読めない。"""
    ask(client, house)

    assert bodies(read_page(client, house)) == ["窓の幅は？"]
    for person in (OTHER_PERSON, OWNER):
        assert bodies(read_page(client, house, person)) == []


def test_messages_cannot_be_read_while_the_property_is_hidden(
    client: TestClient, ai: FakeAi, house: Property, session: Session
):
    ask(client, house)
    house.published = False
    session.commit()

    response = client.get(f"/api/properties/{house.id}/chat-messages", headers=PERSON)

    assert response.status_code == 404
    assert read_page(client, house, OWNER)["messages"] == []


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_question_without_a_complete_answer_is_not_kept(
    client: TestClient, ai: FakeAi, house: Property, session: Session, stop_reason: str
):
    ai.will_answer(text_block("幅は"), stop_reason=stop_reason)

    assert ask(client, house)[-1]["type"] == "answer_failure"
    assert session.scalar(select(func.count()).select_from(Conversation)) == 0


def test_unknown_property_is_not_found(client: TestClient, cognito_keys: None):
    assert client.get("/api/properties/0/chat-messages", headers=PERSON).status_code == 404
