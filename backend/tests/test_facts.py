import json
import math
from collections.abc import Callable
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.facts.schemas import NewFact
from app.facts.validation import MAX_DEPTH
from tests.nested_values import in_list, in_object, nest
from tests.sample_scan import SampleScan

pytestmark = pytest.mark.usefixtures("logged_in_as_company", "listed_sample")

NEW_WIDTH = {
    "key": "opening.width_m",
    "value": 2.5,
    "unit": "m",
    "source": "human_input",
    "method": {"tool": "tape-measure"},
    "created_by": "sample-user",
}


@pytest.fixture
def facts_url(sample: SampleScan) -> str:
    return f"/api/entities/{sample.window_opening.entity_id}/facts"


def values_and_statuses(client: TestClient, facts_url: str) -> list[tuple[float, str]]:
    facts = client.get(facts_url, params={"all": True}).json()
    return [(fact["value"], fact["status"]) for fact in facts]


def test_only_adopted_values_are_listed_unless_all_is_asked(client: TestClient, facts_url: str):
    [adopted] = client.get(facts_url).json()

    assert (adopted["key"], adopted["value"]) == ("opening.width_m", 2.0)
    assert (adopted["source"], adopted["method"]) == ("measured_3dgs", {"tool": "sample"})
    assert values_and_statuses(client, facts_url) == [(2.0, "adopted"), (3.0, "candidate")]


def test_value_entered_by_a_person_is_adopted(client: TestClient, facts_url: str):
    response = client.post(facts_url, json=NEW_WIDTH)

    assert response.status_code == 201
    assert response.json().items() >= {**NEW_WIDTH, "status": "adopted"}.items()
    assert client.get(facts_url).json() == [response.json()]
    assert values_and_statuses(client, facts_url) == [
        (2.0, "candidate"),
        (3.0, "candidate"),
        (2.5, "adopted"),
    ]


def test_value_that_breaks_the_rules_of_its_kind_is_not_added(client: TestClient, facts_url: str):
    response = client.post(facts_url, json={**NEW_WIDTH, "unit": "cm"})

    assert response.status_code == 400
    assert response.json() == {"detail": 'opening.width_m の unit は "m" です'}
    assert len(values_and_statuses(client, facts_url)) == 2


@pytest.mark.parametrize("wrap", [in_list, in_object])
@pytest.mark.parametrize("name", NewFact.model_fields)
def test_value_nested_too_deeply_is_not_added(
    client: TestClient, facts_url: str, name: str, wrap: Callable[[Any], Any]
):
    response = client.post(facts_url, json={**NEW_WIDTH, name: nest(wrap, MAX_DEPTH + 1)})

    assert response.status_code == 422
    assert [error["loc"] for error in response.json()["detail"]] == [["body", name]]
    assert len(values_and_statuses(client, facts_url)) == 2


def test_deep_value_is_refused_with_the_limit(client: TestClient, facts_url: str):
    evidence = nest(in_list, MAX_DEPTH + 1)

    response = client.post(facts_url, json={**NEW_WIDTH, "evidence": evidence})

    message = f"入れ子は {MAX_DEPTH} 段までです"
    assert response.json() == {
        "detail": [{"type": "value_error", "loc": ["body", "evidence"], "msg": message}]
    }


def test_value_at_the_depth_limit_is_returned(
    client: TestClient, facts_url: str, sample: SampleScan
):
    """受け付けた値は、値を返すどの API でも、応答の JSON にできる。"""
    uncertainty = nest(in_object, MAX_DEPTH)

    response = client.post(facts_url, json={**NEW_WIDTH, "uncertainty": uncertainty})

    assert response.status_code == 201
    for path in (
        facts_url,
        f"/api/scans/{sample.scan.key}/scene-facts",
        f"/api/objects/{sample.window.id}",
    ):
        assert json.dumps(uncertainty, separators=(",", ":")) in client.get(path).text


@pytest.mark.parametrize("extra", [{"source": "measured_3dgs"}, {"status": "adopted"}])
def test_measured_values_and_statuses_are_not_accepted(
    client: TestClient, facts_url: str, extra: dict[str, str]
):
    assert client.post(facts_url, json={**NEW_WIDTH, **extra}).status_code == 422


@pytest.mark.parametrize(
    "tool",
    [
        pytest.param("\0", id="nul"),
        pytest.param("\ud800", id="lone-surrogate"),
        pytest.param(math.nan, id="nan"),
        pytest.param(math.inf, id="infinity"),
    ],
)
def test_value_that_the_database_refuses_is_an_invalid_input(
    client: TestClient, facts_url: str, tool: str | float
):
    body = json.dumps({**NEW_WIDTH, "method": {"tool": tool}})

    response = client.post(facts_url, content=body, headers={"Content-Type": "application/json"})

    assert response.status_code == 422
    assert len(values_and_statuses(client, facts_url)) == 2


@pytest.mark.parametrize(
    "name",
    [
        "key",
        "frame",
        "source",
        "method",
        "uncertainty",
        "evidence",
        "created_by",
        pytest.param("\ud800", id="unknown"),
    ],
)
def test_lone_surrogate_is_an_invalid_input(client: TestClient, facts_url: str, name: str):
    """UTF-8 に変換できないので、項目の形に合っていても、DB に送るときに失敗する。"""
    body = json.dumps({**NEW_WIDTH, name: "\ud800"})

    response = client.post(facts_url, content=body, headers={"Content-Type": "application/json"})

    assert response.status_code == 422
    assert len(values_and_statuses(client, facts_url)) == 2


def test_id_that_the_database_refuses_is_an_invalid_input(client: TestClient):
    response = client.get(f"/api/entities/{2**63}/facts")

    assert response.status_code == 422
    assert response.json() == {
        "detail": [{"type": "value_error", "loc": [], "msg": "DB が受け付けない値が入っています"}]
    }


def test_candidate_can_be_adopted(client: TestClient, facts_url: str):
    candidate = client.get(facts_url, params={"all": True}).json()[1]

    response = client.post(f"/api/facts/{candidate['id']}/adopt")

    assert response.status_code == 200
    assert response.json() == {**candidate, "status": "adopted"}
    assert values_and_statuses(client, facts_url) == [(2.0, "candidate"), (3.0, "adopted")]


def test_unknown_entity_or_fact_is_not_found(client: TestClient):
    assert client.get("/api/entities/0/facts").status_code == 404
    assert client.post("/api/entities/0/facts", json=NEW_WIDTH).status_code == 404
    assert client.post("/api/facts/0/adopt").status_code == 404
