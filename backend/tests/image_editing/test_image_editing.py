"""家の画面の画像を、指示のとおりに変える。OpenAI には送らず、決めておいた答えを返す。"""

import json
from base64 import b64encode
from collections.abc import Callable
from io import BytesIO
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from PIL import Image
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.image_editing.openai_images import get_openai_client
from app.main import app
from app.properties.models import Property
from tests.cognito_tokens import login_as
from tests.sample_property import UNPUBLISHED, property_scan, save_property
from tests.sample_scan import SampleScan

SIZE = (1536, 864)
CREATED = b64encode(b"\xff\xd8\xffcreated").decode()
INSTRUCTION = "囲んだ所にソファを置いて"

pytestmark = pytest.mark.usefixtures("cognito_keys")


def draw(format: str, mode: str = "RGB", size: tuple[int, int] = SIZE) -> str:
    content = BytesIO()
    Image.new(mode, size).save(content, format)
    return b64encode(content.getvalue()).decode()


PICTURE = draw("JPEG")
MARKUP = draw("PNG", "RGBA")
EDIT = {"picture": PICTURE, "markup": MARKUP, "instruction": INSTRUCTION}


class FakeOpenAi:
    def __init__(self) -> None:
        # 届いたリクエスト。OpenAI に送った JSON のまま
        self.requests: list[dict[str, Any]] = []
        self.respond: Callable[[], httpx2.Response] = lambda: httpx2.Response(
            200, json={"data": [{"b64_json": CREATED}]}
        )

    def will_fail(self, status: int, **error: str) -> None:
        self.respond = lambda: httpx2.Response(status, json={"error": error})

    def will_raise(self, error: Exception) -> None:
        def respond() -> httpx2.Response:
            raise error

        self.respond = respond

    def client(self) -> httpx2.AsyncClient:
        transport = httpx2.MockTransport(self._receive)
        return httpx2.AsyncClient(transport=transport, base_url="http://openai.test/v1")

    def _receive(self, request: httpx2.Request) -> httpx2.Response:
        assert request.url.path == "/v1/images/edits"
        self.requests.append(json.loads(request.content))
        return self.respond()


@pytest.fixture
def openai(client: TestClient) -> FakeOpenAi:
    fake = FakeOpenAi()
    app.dependency_overrides[get_openai_client] = fake.client
    return fake


@pytest.fixture
def house(session: Session, sample: SampleScan, owner: Company) -> Property:
    return save_property(session, owner, [property_scan(session, sample.scan)])


def send(client: TestClient, house: Property, **changes: Any) -> httpx2.Response:
    body = {**EDIT, **changes}
    headers = login_as("person-1")
    return client.post(f"/api/properties/{house.id}/image-edits", json=body, headers=headers)


def events_in(response: httpx2.Response) -> list[dict[str, Any]]:
    assert response.status_code == 200
    data = [line for line in response.text.splitlines() if line.startswith("data: ")]
    return [json.loads(line.removeprefix("data: ")) for line in data]


def test_circled_screen_is_edited_in_the_same_size(
    client: TestClient, openai: FakeOpenAi, house: Property
):
    assert events_in(send(client, house)) == [{"type": "edited_image", "picture": CREATED}]

    [request] = openai.requests
    prompt = request.pop("prompt")
    assert INSTRUCTION in prompt
    assert "目印" in prompt
    assert request == {
        "model": "gpt-image-2.6-flare",
        "quality": "low",
        "complexity": "low",
        "size": "1536x864",
        "output_format": "jpeg",
        "store": False,
        "images": [{"image_url": f"data:image/jpeg;base64,{PICTURE}"}],
        "markup": {"image_url": f"data:image/png;base64,{MARKUP}"},
    }


@pytest.mark.parametrize(
    ("status", "error", "reason"),
    [
        (400, {"type": "image_generation_user_error", "code": "moderation_blocked"}, "refused"),
        (400, {"type": "invalid_request_error"}, "unavailable"),
        (401, {"code": "invalid_api_key"}, "unavailable"),
        (429, {"code": "rate_limit_exceeded"}, "busy"),
        (429, {"code": "insufficient_quota"}, "unavailable"),
        (500, {"type": "server_error"}, "busy"),
    ],
)
def test_reason_of_a_failure_is_told(
    client: TestClient,
    openai: FakeOpenAi,
    house: Property,
    status: int,
    error: dict[str, str],
    reason: str,
):
    openai.will_fail(status, **error)

    assert events_in(send(client, house)) == [{"type": "image_edit_failure", "reason": reason}]


@pytest.mark.parametrize(
    ("error", "reason"),
    [
        (httpx2.ReadTimeout("作り終わらない"), "timeout"),
        (httpx2.ConnectTimeout("つながらない"), "busy"),
        (httpx2.ConnectError("つながらない"), "busy"),
    ],
)
def test_reason_is_told_when_no_answer_arrives(
    client: TestClient, openai: FakeOpenAi, house: Property, error: Exception, reason: str
):
    openai.will_raise(error)

    assert events_in(send(client, house)) == [{"type": "image_edit_failure", "reason": reason}]


def test_error_from_a_server_on_the_way_is_told_as_busy(
    client: TestClient, openai: FakeOpenAi, house: Property
):
    openai.respond = lambda: httpx2.Response(502, text="<html>Bad Gateway</html>")

    assert events_in(send(client, house)) == [{"type": "image_edit_failure", "reason": "busy"}]


@pytest.mark.parametrize(
    ("changes", "status"),
    [
        ({"instruction": " \n"}, 422),
        ({"instruction": "あ" * 501}, 422),
        ({"picture": draw("PNG")}, 415),
        ({"picture": b64encode(b"%PDF-1.7").decode()}, 415),
        ({"markup": PICTURE}, 415),
        ({"markup": draw("PNG", "RGBA", (1536, 880))}, 422),
        ({"picture": "A" * 6_000_000}, 413),
    ],
)
def test_broken_request_is_refused(
    client: TestClient, openai: FakeOpenAi, house: Property, changes: dict[str, Any], status: int
):
    assert send(client, house, **changes).status_code == status
    assert openai.requests == []


def test_request_without_circled_lines_is_refused(
    client: TestClient, openai: FakeOpenAi, house: Property
):
    body = {"picture": PICTURE, "instruction": INSTRUCTION}
    response = client.post(
        f"/api/properties/{house.id}/image-edits", json=body, headers=login_as("person-1")
    )

    assert response.status_code == 422
    assert openai.requests == []


def test_reason_is_told_without_an_api_key(client: TestClient, house: Property):
    response = send(client, house)

    assert response.status_code == 503
    assert response.json() == {"detail": "画像を作る AI の API キーが設定されていません"}


def test_only_viewers_of_the_house_can_edit(
    client: TestClient, session: Session, openai: FakeOpenAi, house: Property
):
    anonymous = client.post(f"/api/properties/{house.id}/image-edits", json=EDIT)
    assert anonymous.status_code == 401

    house.published = UNPUBLISHED["published"]
    session.commit()
    assert send(client, house).status_code == 404
    assert openai.requests == []
