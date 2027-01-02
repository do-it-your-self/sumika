"""会社だけが、自分の物件の窓とドアの、防犯の指摘を見る。"""

import json
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ai_client import get_ai_client
from app.companies.models import Company
from app.facts.models import Fact
from app.main import app
from app.scene.models import Relation
from app.security_notes.severity import Foothold, height_to_climb, severity_of
from app.settings import settings
from tests.cognito_tokens import login_as
from tests.fake_ai import FakeAi, error_event
from tests.sample_property import UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan, save, save_entity, save_fact

COMPANY = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])
GUEST = login_as("person-1")
ABOVE_GROUND = "opening.height_above_outside_ground_m"


@pytest.fixture
def notes_path(session: Session, sample: SampleScan, owner: Company, cognito_keys: None) -> str:
    """窓の下端は地面から 2.5 m。下に 1.5 m の木があり、屋外の地面に立っている。"""
    save_fact(session, sample.level.entity_id, "level.kind", "outdoor_ground")
    save_fact(session, sample.window_opening.entity_id, ABOVE_GROUND, 2.5, unit="m")
    below = save_entity(session, sample.scan.id, "relation")
    save(
        session,
        Relation(
            scan_id=sample.scan.id,
            entity_id=below.id,
            kind="below",
            subject_entity_id=sample.window_opening.entity_id,
            target_entity_id=sample.tree.entity_id,
        ),
    )
    save_fact(session, below.id, "relation.vertical_offset_m", 1.0, unit="m")
    house = save_property(session, owner, [property_scan(session, sample.scan)], **UNPUBLISHED)
    return f"/api/companies/me/properties/{house.id}/security-notes"


@pytest.fixture
def ai(client: TestClient) -> FakeAi:
    fake = FakeAi()
    app.dependency_overrides[get_ai_client] = fake.client
    return fake


def will_write(ai: FakeAi, *notes: dict[str, Any]) -> None:
    message = {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "test-model",
        "content": [{"type": "text", "text": json.dumps({"notes": notes})}],
        "stop_reason": "end_turn",
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    ai.respond_to_search = lambda _: httpx2.Response(200, json=message)


def notes_of(client: TestClient, path: str) -> dict[str, Any]:
    response = client.get(path, headers=COMPANY)
    assert response.status_code == 200
    return response.json()


@pytest.mark.parametrize(
    ("height_m", "severity"),
    [(-0.1, "high"), (1.0, "high"), (1.01, "medium"), (2.0, "medium"), (2.01, "low")],
)
def test_severity_follows_the_height(height_m: float, severity: str):
    assert severity_of(height_m) == severity


def test_limits_can_be_changed_by_settings(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr(settings, "security_high_max_height_m", 0.5)
    monkeypatch.setattr(settings, "security_medium_max_height_m", 3.0)

    assert [severity_of(height) for height in (0.5, 1.0, 3.0, 3.1)] == [
        "high",
        "medium",
        "medium",
        "low",
    ]


def test_foothold_counts_only_as_far_as_it_can_be_climbed():
    low_box = Foothold("物置", top_m=1.5, gap_m=1.0)
    tall_wall = Foothold("塀", top_m=2.4, gap_m=0.1)

    assert height_to_climb(2.5, []) == 2.5
    assert height_to_climb(2.5, [low_box, tall_wall]) == 1.5


def test_note_tells_the_severity_and_the_values(
    client: TestClient, notes_path: str, sample: SampleScan
):
    assert notes_of(client, notes_path) == {
        "notes": [
            {
                "object_id": sample.window.id,
                "name": "窓 1",
                "severity": "low",
                "evidence": ["外の地面から下端まで約 2.50 m"],
                "text": None,
            }
        ],
    }


def test_no_notes_without_heights(
    client: TestClient, notes_path: str, session: Session, sample: SampleScan
):
    for fact in _facts(session, sample.window_opening.entity_id, 2.5):
        session.delete(fact)
    session.commit()

    assert notes_of(client, notes_path) == {"notes": []}


def test_outdoor_foothold_raises_the_severity(
    client: TestClient, notes_path: str, session: Session, sample: SampleScan
):
    sample.tree.label.name = "shed"
    sample.tree.label.ja = "物置"
    session.commit()

    [note] = notes_of(client, notes_path)["notes"]

    assert note["severity"] == "medium"
    assert note["evidence"][1] == (
        "下に、足場になりうる物置がある。地面から上端まで約 1.50 m、"
        "上端から窓やドアの下端まで約 1.00 m"
    )


def test_indoor_object_is_not_a_foothold(
    client: TestClient, notes_path: str, session: Session, sample: SampleScan
):
    sample.tree.label.name = "shed"
    save_fact(session, sample.level.entity_id, "level.kind", "indoor_floor")
    for fact in _facts(session, sample.level.entity_id, "outdoor_ground"):
        fact.status = "superseded"
    session.commit()

    [note] = notes_of(client, notes_path)["notes"]

    assert note["severity"] == "low"


def test_opening_judged_not_to_be_one_is_left_out(
    client: TestClient, notes_path: str, session: Session, sample: SampleScan
):
    save_fact(session, sample.window_opening.entity_id, "opening.confirmed", "not_opening")
    session.commit()

    assert notes_of(client, notes_path)["notes"] == []


def test_only_the_company_of_the_property_can_see(client: TestClient, notes_path: str, ai: FakeAi):
    for headers, status in ((None, 401), (GUEST, 403), (ANOTHER_COMPANY, 404)):
        assert client.get(notes_path, headers=headers).status_code == status
        assert client.post(f"{notes_path}/texts", headers=headers).status_code == status
    assert ai.searches == []


def test_text_is_written_once(client: TestClient, notes_path: str, ai: FakeAi, sample: SampleScan):
    will_write(
        ai,
        {"id": sample.window_opening.id, "text": " 地面から高い所にあります。 "},
        {"id": sample.window_opening.id + 1000, "text": "知らない番号"},
    )

    written = client.post(f"{notes_path}/texts", headers=COMPANY).json()

    assert written["notes"][0]["text"] == "地面から高い所にあります。"
    assert notes_of(client, notes_path) == written
    assert client.post(f"{notes_path}/texts", headers=COMPANY).json() == written
    assert len(ai.searches) == 1


def test_text_with_a_number_is_not_used(
    client: TestClient, notes_path: str, ai: FakeAi, sample: SampleScan
):
    will_write(ai, {"id": sample.window_opening.id, "text": "地面から約 0.80 m です。"})

    [note] = client.post(f"{notes_path}/texts", headers=COMPANY).json()["notes"]

    assert note["text"] is None


def test_text_is_rewritten_when_the_values_change(
    client: TestClient, notes_path: str, ai: FakeAi, session: Session, sample: SampleScan
):
    window = sample.window_opening
    will_write(ai, {"id": window.id, "text": "前の文"})
    client.post(f"{notes_path}/texts", headers=COMPANY)
    [height] = _facts(session, window.entity_id, 2.5)
    height.value = 0.8
    session.commit()

    [note] = notes_of(client, notes_path)["notes"]
    assert (note["severity"], note["text"]) == ("high", None)

    will_write(ai, {"id": window.id, "text": "新しい文"})
    [note] = client.post(f"{notes_path}/texts", headers=COMPANY).json()["notes"]
    assert note["text"] == "新しい文"


def test_severity_is_shown_even_if_the_ai_fails(client: TestClient, notes_path: str, ai: FakeAi):
    ai.respond_to_search = lambda _: httpx2.Response(500, json=error_event("api_error"))

    assert client.post(f"{notes_path}/texts", headers=COMPANY).status_code == 502
    assert notes_of(client, notes_path)["notes"][0]["severity"] == "low"


def _facts(session: Session, entity_id: int, value: Any) -> list[Fact]:
    rows = session.scalars(select(Fact).where(Fact.subject_entity_id == entity_id))
    return [row for row in rows if row.value == value]
