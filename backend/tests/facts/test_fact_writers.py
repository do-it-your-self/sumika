"""家の寸法などの値は、スキャンの持ち主の会社だけが書き込めること。"""

from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.facts.models import Fact
from tests.cognito_tokens import login_as
from tests.facts.test_facts import NEW_WIDTH
from tests.sample_property import LISTED, UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("cognito_keys")

PERSON = login_as("person-1")
OWNER = login_as("company-1", groups=["company"])
ANOTHER_COMPANY = login_as("company-2", groups=["company"])


def write(client: TestClient, sample: SampleScan, writer: dict[str, str]) -> list[int]:
    """値を足したときと、値を採用にしたときの返事。"""
    facts = f"/api/entities/{sample.window_opening.entity_id}/facts"
    adoption = f"/api/facts/{sample.window_width.id}/adopt"
    return [
        client.post(facts, json=NEW_WIDTH, headers=writer).status_code,
        client.post(adoption, headers=writer).status_code,
    ]


def saved_facts(session: Session) -> list[Any]:
    return list(session.execute(select(Fact.id, Fact.status).order_by(Fact.id)))


@pytest.mark.parametrize("changes", [LISTED, UNPUBLISHED])
def test_owner_can_write(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    changes: dict[str, Any],
):
    save_property(session, owner, [property_scan(session, sample.scan)], **changes)

    assert write(client, sample, OWNER) == [201, 200]


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        (LISTED, 403),
        # 見られない家は、あることも知らせない
        (UNPUBLISHED, 404),
    ],
)
@pytest.mark.parametrize("writer", [PERSON, ANOTHER_COMPANY])
def test_others_cannot_write(
    client: TestClient,
    session: Session,
    sample: SampleScan,
    owner: Company,
    writer: dict[str, str],
    changes: dict[str, Any],
    status: int,
):
    save_property(session, owner, [property_scan(session, sample.scan)], **changes)
    before = saved_facts(session)

    assert write(client, sample, writer) == [status, status]
    session.expire_all()
    assert saved_facts(session) == before


@pytest.mark.usefixtures("owner")
def test_nobody_can_write_to_a_scan_without_an_owner(client: TestClient, sample: SampleScan):
    assert write(client, sample, OWNER) == [403, 403]
