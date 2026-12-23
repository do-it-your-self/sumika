import base64
import os
from pathlib import Path

import anthropic
import httpx2
import pytest

from scan_pipeline.decisions.claude_judge import (
    MAX_TOKENS,
    ClaudeJudge,
    ClaudeSettings,
    ClaudeUnavailable,
)
from scan_pipeline.decisions.point import Answer, Question
from scan_pipeline.records import api_calls
from tests.scan_pipeline.fake_claude import FakeClaude
from tests.scan_pipeline.samples import Verdict

QUESTION = Question("窓を残しますか")


def make_settings(**changes) -> ClaudeSettings:
    values = {"model": "some-model", "input_usd_per_million": 4, "output_usd_per_million": 20}
    return ClaudeSettings(**(values | changes))


@pytest.fixture
def claude() -> FakeClaude:
    return FakeClaude()


def make_judge(
    work_dir: Path, claude: FakeClaude, spent_usd: float = 0.0, **changes
) -> ClaudeJudge:
    settings = make_settings(**changes)
    return ClaudeJudge(settings, api_calls(work_dir), lambda: spent_usd, claude.create_client)


def test_sends_the_pictures_the_question_and_the_shape_of_the_answer(
    work_dir: Path, claude: FakeClaude
) -> None:
    photo = work_dir / "secret-name.jpg"
    photo.write_bytes(b"picture")
    question = Question("窓を残しますか", (photo,))
    make_judge(work_dir, claude, effort="low").ask(question, Verdict, "x")
    [request] = claude.requests
    assert (request["model"], request["max_tokens"]) == ("some-model", MAX_TOKENS)
    [message] = request["messages"]
    source = {"type": "base64", "media_type": "image/jpeg"}
    source["data"] = base64.b64encode(b"picture").decode()
    assert message == {
        "role": "user",
        "content": [
            {"type": "image", "source": source},
            {"type": "text", "text": "窓を残しますか"},
        ],
    }
    schema = request["output_config"]["format"]["schema"]
    assert schema["required"] == ["reason", "keep"]
    assert schema["additionalProperties"] is False
    assert request["output_config"]["effort"] == "low"


def test_leaves_the_effort_to_the_model_unless_it_is_written(
    work_dir: Path, claude: FakeClaude
) -> None:
    make_judge(work_dir, claude).ask(QUESTION, Verdict, "x")
    assert "effort" not in claude.requests[0]["output_config"]


def test_returns_the_answer(work_dir: Path, claude: FakeClaude) -> None:
    reply = make_judge(work_dir, claude).ask(QUESTION, Verdict, "x")
    assert reply.answer == Verdict(keep=True, reason="写真に窓が写っている")
    assert (reply.model, reply.request_id) == ("some-model-1", "req_1")


def test_records_the_tokens_and_the_cost(work_dir: Path, claude: FakeClaude) -> None:
    make_judge(work_dir, claude).ask(QUESTION, Verdict, "keep_opening:opening:1")
    [call] = api_calls(work_dir).read()
    assert call.model_dump(exclude={"created_at"}) == {
        "label": "keep_opening:opening:1",
        "model": "some-model-1",
        "request_id": "req_1",
        "input_tokens": 1200,
        "output_tokens": 300,
        "usd": 0.0108,  # 1200 × 4 ドルと、300 × 20 ドルを、100 万で割って足す
        "stop_reason": "end_turn",
    }


@pytest.mark.parametrize("stop_reason", ["refusal", "max_tokens", "schema_enforcement_failed"])
def test_an_answer_that_was_cut_off_is_not_used(
    work_dir: Path, claude: FakeClaude, stop_reason: str
) -> None:
    claude.stop_reason = stop_reason
    with pytest.raises(ClaudeUnavailable, match=stop_reason):
        make_judge(work_dir, claude).ask(QUESTION, Verdict, "x")
    assert [call.stop_reason for call in api_calls(work_dir).read()] == [stop_reason]


@pytest.mark.parametrize("text", ["", "{", '{"keep": true}', '{"keep": 3, "reason": "x"}'])
def test_an_answer_of_another_shape_is_not_used(
    work_dir: Path, claude: FakeClaude, text: str
) -> None:
    claude.text = text
    with pytest.raises(ClaudeUnavailable, match="答えの形が合わない"):
        make_judge(work_dir, claude).ask(QUESTION, Verdict, "x")
    assert len(api_calls(work_dir).read()) == 1


@pytest.mark.parametrize("status", [400, 401, 429, 500, 529])
def test_an_error_of_the_api_is_a_reason_not_to_use_it(
    work_dir: Path, claude: FakeClaude, status: int
) -> None:
    claude.status = status
    with pytest.raises(ClaudeUnavailable, match="Error: "):
        make_judge(work_dir, claude).ask(QUESTION, Verdict, "x")
    assert api_calls(work_dir).read() == []


def test_a_connection_that_breaks_halfway_is_a_reason_not_to_use_it(
    work_dir: Path, claude: FakeClaude
) -> None:
    claude.error = httpx2.RemoteProtocolError("切れました")
    with pytest.raises(ClaudeUnavailable, match="切れました"):
        make_judge(work_dir, claude).ask(QUESTION, Verdict, "x")


@pytest.mark.parametrize("specified", [False, True])
def test_missing_credentials_are_a_reason_not_to_use_it(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch, specified: bool
) -> None:
    for name in list(os.environ):
        if name.startswith("ANTHROPIC_"):
            monkeypatch.delenv(name)
    # SDK が鍵を探す場所を、何も無いフォルダーにする
    for name in ("APPDATA", "USERPROFILE", "HOME"):
        monkeypatch.setenv(name, str(work_dir))
    if specified:
        monkeypatch.setenv("ANTHROPIC_CONFIG_DIR", str(work_dir))

    def refuse(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("鍵が無いのに送ろうとした")

    def create_client() -> anthropic.Anthropic:
        http_client = anthropic.DefaultHttpxClient(transport=httpx2.MockTransport(refuse))
        return anthropic.Anthropic(max_retries=0, http_client=http_client)

    judge = ClaudeJudge(make_settings(), api_calls(work_dir), lambda: 0.0, create_client)
    with pytest.raises(ClaudeUnavailable):
        judge.ask(QUESTION, Verdict, "x")


def test_does_not_ask_beyond_the_budget(work_dir: Path, claude: FakeClaude) -> None:
    with pytest.raises(ClaudeUnavailable, match="費用が上限の 2.0 ドルに達した"):
        make_judge(work_dir, claude, spent_usd=2.0, max_usd=2.0).ask(QUESTION, Verdict, "x")
    assert claude.requests == []
    make_judge(work_dir, claude, spent_usd=1.99, max_usd=2.0).ask(QUESTION, Verdict, "x")
    assert len(claude.requests) == 1


def test_the_digest_changes_with_anything_that_is_asked(work_dir: Path, claude: FakeClaude) -> None:
    class OtherVerdict(Answer):
        drop: bool

    photos = [work_dir / name for name in ("a.jpg", "same.jpg", "b.jpg")]
    for photo, data in zip(photos, (b"a", b"a", b"b"), strict=True):
        photo.write_bytes(data)
    judge = make_judge(work_dir, claude)
    digest = judge.digest(Question("残しますか", (photos[0],)), Verdict)
    assert judge.digest(Question("残しますか", (photos[1],)), Verdict) == digest
    others = [
        judge.digest(Question("消しますか", (photos[0],)), Verdict),
        judge.digest(Question("残しますか", (photos[2],)), Verdict),
        judge.digest(Question("残しますか"), Verdict),
        judge.digest(Question("残しますか", (photos[0],)), OtherVerdict),
        make_judge(work_dir, claude, model="other-model").digest(
            Question("残しますか", (photos[0],)), Verdict
        ),
    ]
    assert len({digest, *others}) == 6
