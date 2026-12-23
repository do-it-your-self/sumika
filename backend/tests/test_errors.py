import pytest
from fastapi import Response
from fastapi.testclient import TestClient

from app.database import get_session
from app.main import app


def test_encoding_mistake_of_the_server_is_a_server_error(monkeypatch: pytest.MonkeyPatch):
    """入力と関係の無い変換の失敗まで、入力エラーに見せない。"""

    def set_japanese_header(response: Response) -> None:
        response.headers["X-Name"] = "窓"

    monkeypatch.setitem(app.dependency_overrides, get_session, set_japanese_header)
    client = TestClient(app, raise_server_exceptions=False)

    assert client.get("/api/scans").status_code == 500
