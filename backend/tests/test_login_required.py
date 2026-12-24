"""家のデータを、ログインしていない人に渡さないこと。"""

import re

import pytest
from fastapi.testclient import TestClient

from app.main import app
from tests.cognito_tokens import login_as
from tests.sample_scan import SampleScan


def test_only_the_health_check_works_without_login(client: TestClient):
    """API を足したときに、ログインの確認を忘れると落ちる。"""
    open_to_everyone = [
        f"{method} {path}"
        for path, methods in app.openapi()["paths"].items()
        for method in methods
        if client.request(method, re.sub(r"{\w+}", "1", path)).status_code != 401
    ]

    assert open_to_everyone == ["get /api/health"]


@pytest.mark.usefixtures("cognito_keys")
@pytest.mark.parametrize("groups", [None, ["company"]])
def test_both_general_users_and_companies_can_see_the_house(
    client: TestClient, listed_sample: SampleScan, groups: list[str] | None
):
    login = login_as("person-1", groups=groups)

    [scan] = client.get("/api/scans", headers=login).json()
    image = client.get(f"/api/photos/{listed_sample.front_photo.id}/image", headers=login)

    assert scan["id"] == listed_sample.scan.id
    assert image.content == b"front.jpg"
