"""アクセストークンの確かめ方。ログインが要るエンドポイントを呼んで確かめる。"""

import time
from typing import Any

import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi.testclient import TestClient
from httpx import Response
from jwt import PyJWKClient
from jwt.exceptions import PyJWKClientConnectionError

from app.settings import settings
from tests.cognito_tokens import access_token_claims, sign

pytestmark = pytest.mark.usefixtures("cognito_keys")


def call_with(client: TestClient, authorization: str) -> Response:
    return client.get("/api/users/me", headers={"Authorization": authorization})


def assert_login_is_required(response: Response) -> None:
    assert response.status_code == 401
    assert response.json() == {"detail": "ログインし直してください"}
    assert response.headers["WWW-Authenticate"] == "Bearer"


def test_valid_token_is_accepted(client: TestClient):
    assert call_with(client, f"Bearer {sign(access_token_claims())}").status_code == 200


@pytest.mark.parametrize(
    "changes",
    [
        pytest.param({"exp": int(time.time()) - 1}, id="expired"),
        pytest.param(
            {"iss": "https://cognito-idp.ap-northeast-1.amazonaws.com/ap-northeast-1_Other"},
            id="another issuer",
        ),
        pytest.param({"client_id": "another-client"}, id="another client"),
        pytest.param({"token_use": "id"}, id="another kind"),
    ],
)
def test_token_with_a_wrong_value_is_refused(client: TestClient, changes: dict[str, Any]):
    assert_login_is_required(call_with(client, f"Bearer {sign(access_token_claims() | changes)}"))


@pytest.mark.parametrize("missing", ["exp", "iss", "client_id", "token_use", "sub"])
def test_token_without_a_needed_value_is_refused(client: TestClient, missing: str):
    claims = access_token_claims()
    del claims[missing]

    assert_login_is_required(call_with(client, f"Bearer {sign(claims)}"))


def test_id_token_is_refused(client: TestClient):
    """ID トークンは、同じ鍵で署名されていて、期限と発行元も正しい。"""
    claims = access_token_claims() | {
        "token_use": "id",
        "aud": "test-web-client",
        "email": "person-1@example.com",
    }
    del claims["client_id"], claims["scope"]

    assert_login_is_required(call_with(client, f"Bearer {sign(claims)}"))


def test_token_signed_by_someone_else_is_refused(client: TestClient):
    another_key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = [
        sign(access_token_claims(), key=another_key),
        sign(access_token_claims(), key=another_key, key_id="unknown-key"),
        sign(access_token_claims(), key="a shared secret of 32 or more bytes", algorithm="HS256"),
        sign(access_token_claims(), key="", algorithm="none"),
    ]

    for token in forged:
        assert_login_is_required(call_with(client, f"Bearer {token}"))


def test_request_without_a_token_is_refused(client: TestClient):
    assert_login_is_required(client.get("/api/users/me"))
    for authorization in ("Bearer", "Bearer broken", "Bearer a.b.c", "Basic dXNlcjpwYXNz"):
        assert_login_is_required(call_with(client, authorization))


def test_token_is_accepted_even_if_the_clock_is_slow(client: TestClient):
    in_a_minute = int(time.time()) + 60
    token = sign(access_token_claims() | {"iat": in_a_minute, "auth_time": in_a_minute})

    assert call_with(client, f"Bearer {token}").status_code == 200


@pytest.mark.parametrize("name", ["cognito_user_pool_id", "cognito_web_client_id"])
def test_missing_setting_is_not_a_login_problem(
    client: TestClient, monkeypatch: pytest.MonkeyPatch, name: str
):
    monkeypatch.setattr(settings, name, "")

    with pytest.raises(RuntimeError, match=name.upper()):
        call_with(client, f"Bearer {sign(access_token_claims())}")


def test_failure_to_reach_cognito_is_not_a_login_problem(
    client: TestClient, monkeypatch: pytest.MonkeyPatch
):
    def fail_to_connect(_client: PyJWKClient) -> None:
        raise PyJWKClientConnectionError("timed out")

    monkeypatch.setattr(PyJWKClient, "fetch_data", fail_to_connect)

    with pytest.raises(PyJWKClientConnectionError):
        call_with(client, f"Bearer {sign(access_token_claims())}")
