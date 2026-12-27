import json
from typing import get_args

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.orm import Session

from app.database import engine
from app.facts.validation import VALUE_SHAPES
from app.kinds.models import FactKey
from app.kinds.schemas import ValueType
from app.kinds.sync import MASTER_DIR
from app.main import app
from tests.cognito_tokens import login_as


def read_master(file_name: str) -> list[dict]:
    return json.loads((MASTER_DIR / file_name).read_text(encoding="utf-8"))


@pytest.mark.usefixtures("logged_in")
def test_api_returns_every_fact_key(client: TestClient):
    fact_keys = client.get("/api/fact-keys").json()

    assert {row["key"]: row for row in fact_keys} == {
        row["key"]: row for row in read_master("fact_keys.json")
    }


@pytest.mark.usefixtures("logged_in")
def test_api_returns_every_relation_kind(client: TestClient):
    relation_kinds = client.get("/api/relation-kinds").json()

    assert {row["kind"]: row for row in relation_kinds} == {
        row["kind"]: row for row in read_master("relation_kinds.json")
    }


def test_only_enums_list_their_values():
    for row in read_master("fact_keys.json"):
        assert (row["values"] is not None) == (row["value_type"] == "enum"), row["key"]


def test_every_value_type_has_a_shape():
    assert set(VALUE_SHAPES) == set(get_args(ValueType))


@pytest.mark.usefixtures("cognito_keys")
def test_starting_the_api_brings_the_kinds_up_to_date():
    with Session(engine) as session:
        session.execute(
            update(FactKey).where(FactKey.key == "opening.width_m").values(ja="古い説明")
        )
        session.commit()

    with TestClient(app, headers=login_as("person-1")) as client:
        fact_keys = client.get("/api/fact-keys").json()

    descriptions = {row["key"]: row["ja"] for row in fact_keys}
    assert descriptions["opening.width_m"] == "幅"
