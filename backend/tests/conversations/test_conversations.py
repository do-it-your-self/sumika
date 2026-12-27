"""チャットの質問と答えが残り、本人だけが読み返せること。"""

import json
from base64 import b64encode
from datetime import datetime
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
    **params: int,
) -> list[dict[str, Any]]:
    response = client.post(
        f"/api/properties/{house.id}/chat",
        json={"question": question, "viewpoint": viewpoint, "screen": screen},
        params=params,
        headers=person,
    )
    assert response.status_code == 200
    lines = [line for line in response.text.splitlines() if line.startswith("data: ")]
    return [json.loads(line.removeprefix("data: ")) for line in lines]


def start_conversation(
    client: TestClient, house: Property, person: dict[str, str] = PERSON, **asked: Any
) -> int:
    *_, saved, end = ask(client, house, person, **asked)
    assert (saved["type"], end["type"]) == ("conversation_saved", "answer_end")
    return saved["conversation_id"]


def listed_ids(client: TestClient, person: dict[str, str] = PERSON) -> list[int]:
    return [row["id"] for row in client.get("/api/conversations", headers=person).json()]


def read_status(client: TestClient, conversation_id: int, person: dict[str, str] = PERSON) -> int:
    return client.get(f"/api/conversations/{conversation_id}", headers=person).status_code


def test_answer_can_be_read_again_with_what_it_is_based_on(
    client: TestClient, ai: FakeAi, house: Property, session: Session, sample: SampleScan
):
    names = [found.basis.name for found in describe_measurements(session, sample.scan)]
    width = names.index("窓の幅")
    ai.will_answer(
        text_block("幅は", "2 m です。", citations=[cite_measurements(0, width, width + 1)]),
        text_block("\n\n【一般知識】窓の幅は家ごとに違います。"),
    )
    _, _, basis, *_, saved, _ = ask(client, house, question="  窓の幅は？ ")

    found = client.get(f"/api/conversations/{saved['conversation_id']}", headers=PERSON).json()

    assert datetime.fromisoformat(found.pop("started_at")).tzinfo
    question, answer = found.pop("messages")
    assert found == {
        "id": saved["conversation_id"],
        "property_id": house.id,
        "property_name": "見本の家",
    }
    assert (question["role"], question["body"]) == ("user", "窓の幅は？")
    assert answer["role"] == "assistant"
    assert basis["basis"]["objects"]
    assert answer["paragraphs"] == [
        {"text": "幅は2 m です。", "bases": [basis["basis"]]},
        {"text": "窓の幅は家ごとに違います。", "bases": [{"type": "general_knowledge"}]},
    ]


def test_following_questions_are_kept_in_the_same_conversation(
    client: TestClient, ai: FakeAi, house: Property
):
    first = start_conversation(client, house, question="窓の幅は？")
    assert start_conversation(client, house, question="高さは？", conversation_id=first) == first
    second = start_conversation(client, house, question="ドアは？")

    rows = client.get("/api/conversations", headers=PERSON).json()

    assert [(row["id"], row["first_question"]) for row in rows] == [
        (second, "ドアは？"),
        (first, "窓の幅は？"),
    ]
    messages = client.get(f"/api/conversations/{first}", headers=PERSON).json()["messages"]
    assert [message["role"] for message in messages] == ["user", "assistant"] * 2
    assert [message.get("body") for message in messages[::2]] == ["窓の幅は？", "高さは？"]


def read_viewpoints(client: TestClient, conversation: int) -> list[dict[str, float] | None]:
    messages = client.get(f"/api/conversations/{conversation}", headers=PERSON).json()["messages"]
    return [message["viewpoint"] for message in messages if message["role"] == "user"]


def test_each_question_keeps_the_viewpoint_until_another_scan_is_shown(
    client: TestClient, ai: FakeAi, house: Property, session: Session, sample: SampleScan
):
    here = {"x": 1.5, "y": 1.2, "z": -3.0, "yaw": 0.5, "pitch": -0.25}
    there = here | {"x": 4.0}
    conversation = start_conversation(client, house, viewpoint=here)
    start_conversation(client, house, viewpoint=there, conversation_id=conversation)
    start_conversation(client, house, conversation_id=conversation)

    assert read_viewpoints(client, conversation) == [here, there, None]

    house.scans[0].is_default = False
    house.scans.append(property_scan(session, sample.scan))
    session.commit()

    assert read_viewpoints(client, conversation) == [None, None, None]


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
    conversation = start_conversation(client, house, screen=screen)
    start_conversation(client, house, conversation_id=conversation)

    messages = client.get(f"/api/conversations/{conversation}", headers=PERSON).json()["messages"]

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


def test_only_the_person_who_asked_can_read_the_conversation(
    client: TestClient, ai: FakeAi, house: Property
):
    """物件を持つ会社も、ほかの人の会話は読めない。"""
    conversation = start_conversation(client, house)

    assert (listed_ids(client), read_status(client, conversation)) == ([conversation], 200)
    for person in (OTHER_PERSON, OWNER):
        assert (listed_ids(client, person), read_status(client, conversation, person)) == ([], 404)


def test_conversation_cannot_be_read_while_the_property_is_hidden(
    client: TestClient, ai: FakeAi, house: Property, session: Session
):
    """一覧に、物件の名前と日付だけが残る。もう一度掲載されたら、また読める。"""
    asked_by_person = start_conversation(client, house)
    asked_by_owner = start_conversation(client, house, OWNER)

    house.published = False
    session.commit()

    [hidden] = client.get("/api/conversations", headers=PERSON).json()
    assert datetime.fromisoformat(hidden.pop("started_at")).tzinfo
    assert hidden == {
        "id": asked_by_person,
        "property_id": house.id,
        "property_name": "見本の家",
        "first_question": None,
    }
    assert read_status(client, asked_by_person) == 404
    [shown] = client.get("/api/conversations", headers=OWNER).json()
    assert (shown["id"], shown["first_question"]) == (asked_by_owner, "窓の幅は？")
    assert read_status(client, asked_by_owner, OWNER) == 200

    house.published = True
    session.commit()

    [shown_again] = client.get("/api/conversations", headers=PERSON).json()
    assert shown_again["first_question"] == "窓の幅は？"
    assert read_status(client, asked_by_person) == 200


def test_conversation_of_someone_else_or_another_property_cannot_be_continued(
    client: TestClient,
    ai: FakeAi,
    house: Property,
    session: Session,
    sample: SampleScan,
    owner: Company,
):
    conversation = start_conversation(client, house)
    neighbor = save_property(session, owner, [property_scan(session, sample.scan)])
    ai.requests.clear()

    for chosen, person in [(house, OTHER_PERSON), (neighbor, PERSON)]:
        response = client.post(
            f"/api/properties/{chosen.id}/chat",
            json={"question": "高さは？"},
            params={"conversation_id": conversation},
            headers=person,
        )
        assert response.status_code == 404

    assert ai.requests == []
    assert session.scalar(select(func.count()).select_from(Message)) == 2


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens"])
def test_question_without_a_complete_answer_is_not_kept(
    client: TestClient, ai: FakeAi, house: Property, session: Session, stop_reason: str
):
    ai.will_answer(text_block("幅は"), stop_reason=stop_reason)

    assert ask(client, house)[-1]["type"] == "answer_failure"
    assert session.scalar(select(func.count()).select_from(Conversation)) == 0


def test_unknown_conversation_is_not_found(client: TestClient, cognito_keys: None):
    assert read_status(client, 0) == 404
