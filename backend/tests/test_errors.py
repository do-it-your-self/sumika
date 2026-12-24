import sys

import pytest
from fastapi import Response
from fastapi.testclient import TestClient

from app.database import get_session
from app.main import app

DEPTH = sys.getrecursionlimit()


@pytest.mark.usefixtures("logged_in")
@pytest.mark.parametrize(
    "value",
    [
        pytest.param("NaN", id="nan"),
        pytest.param("Infinity", id="infinity"),
        pytest.param("[" * DEPTH + "]" * DEPTH, id="nested-too-deeply"),
    ],
)
def test_invalid_item_is_reported_even_if_json_cannot_hold_its_value(
    client: TestClient, value: str
):
    response = client.post(
        "/api/entities/1/facts",
        content=f'{{"created_by": {value}}}',
        headers={"Content-Type": "application/json"},
    )

    assert response.status_code == 422
    assert {
        "type": "string_type",
        "loc": ["body", "created_by"],
        "msg": "Input should be a valid string",
    } in response.json()["detail"]


@pytest.mark.usefixtures("logged_in")
def test_only_where_and_why_is_reported(client: TestClient):
    """元の入力や、FastAPI が付ける補足（ctx）は返さない。"""
    response = client.post(
        "/api/entities/1/facts", content="{", headers={"Content-Type": "application/json"}
    )

    assert response.json() == {
        "detail": [{"type": "json_invalid", "loc": ["body", 1], "msg": "JSON decode error"}]
    }


@pytest.mark.usefixtures("logged_in")
def test_body_that_is_not_utf_8_is_an_invalid_input(client: TestClient):
    response = client.post("/api/entities/1/facts", content=b"\xff")

    assert response.status_code == 422


def test_encoding_mistake_of_the_server_is_a_server_error(monkeypatch: pytest.MonkeyPatch):
    """入力と関係の無い変換の失敗まで、入力エラーに見せない。"""

    def set_japanese_header(response: Response) -> None:
        response.headers["X-Name"] = "窓"

    monkeypatch.setitem(app.dependency_overrides, get_session, set_japanese_header)

    with pytest.raises(UnicodeEncodeError):
        TestClient(app).get("/api/health")
