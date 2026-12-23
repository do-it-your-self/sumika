"""判断を Claude に聞き、かかった費用を記録する。"""

import base64
import hashlib
import json
import mimetypes
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import anthropic
from pydantic import BaseModel, ConfigDict, ValidationError

from scan_pipeline.decisions.point import Answer, Question
from scan_pipeline.records import ApiCall, RecordFile

# 考える分も数えるので、答えの長さよりずっと多くしておく
MAX_TOKENS = 64_000


class ClaudeSettings(BaseModel):
    """モデルは答えと費用を左右するので、標準を決めずに、単価と一緒に必ず書いてもらう。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model: str
    input_usd_per_million: float
    output_usd_per_million: float
    max_usd: float = 50.0
    """1 つのスキャンに使ってよい費用。達したら、残りの判断は規則で決める。"""
    effort: Literal["low", "medium", "high", "xhigh", "max"] | None = None
    """どれだけ考えてから答えるか。省くと、モデルの標準になる。"""


class ClaudeUnavailable(Exception):
    """Claude の答えを使えない理由。"""


@dataclass(frozen=True)
class ClaudeReply[A: Answer]:
    answer: A
    model: str
    request_id: str | None


class ClaudeJudge:
    def __init__(
        self,
        settings: ClaudeSettings,
        calls: RecordFile[ApiCall],
        spent_usd: Callable[[], float],
        create_client: Callable[[], anthropic.Anthropic],
    ):
        self._settings = settings
        self._calls = calls
        self._spent_usd = spent_usd
        self._create_client = create_client

    def digest(self, question: Question, answer_type: type[Answer]) -> str:
        """聞く中身の要約。モデル、文、画像、答えの形のどれを変えても変わる。"""
        request = json.dumps(self._request(question, answer_type), sort_keys=True)
        return hashlib.sha256(request.encode()).hexdigest()

    def ask[A: Answer](
        self, question: Question, answer_type: type[A], label: str
    ) -> ClaudeReply[A]:
        """答えを使えないときは、理由を付けて ClaudeUnavailable を出す。"""
        if self._spent_usd() >= self._settings.max_usd:
            raise ClaudeUnavailable(f"費用が上限の {self._settings.max_usd} ドルに達した")
        try:
            # 返事に何分もかかることがある。少しずつ受け取れば、待つ間に接続が切れない
            with self._create_client().messages.stream(
                **self._request(question, answer_type)
            ) as stream:
                message = stream.get_final_message()
                request_id = stream.request_id
        # 認証の情報がどこにも無いとき、SDK は TypeError を出す
        except (anthropic.AnthropicError, TypeError) as error:
            raise ClaudeUnavailable(f"{type(error).__name__}: {error}") from error
        self._record(label, message, request_id)
        return ClaudeReply(_parse(message, answer_type), message.model, request_id)

    def _request(self, question: Question, answer_type: type[Answer]) -> dict[str, Any]:
        content = [_image_block(path) for path in question.images]
        content.append({"type": "text", "text": question.text})
        schema = anthropic.transform_schema(answer_type)
        output_config = {"format": {"type": "json_schema", "schema": schema}}
        if self._settings.effort is not None:
            output_config["effort"] = self._settings.effort
        return {
            "model": self._settings.model,
            "max_tokens": MAX_TOKENS,
            "output_config": output_config,
            "messages": [{"role": "user", "content": content}],
        }

    def _record(self, label: str, message: anthropic.types.Message, request_id: str | None) -> None:
        usage = message.usage
        input_usd = usage.input_tokens * self._settings.input_usd_per_million / 1_000_000
        output_usd = usage.output_tokens * self._settings.output_usd_per_million / 1_000_000
        self._calls.append(
            ApiCall(
                label=label,
                model=message.model,
                request_id=request_id,
                input_tokens=usage.input_tokens,
                output_tokens=usage.output_tokens,
                usd=round(input_usd + output_usd, 6),
                stop_reason=message.stop_reason,
                created_at=datetime.now(UTC),
            )
        )


def _image_block(path: Path) -> dict[str, Any]:
    media_type, _ = mimetypes.guess_type(path.name)
    data = base64.standard_b64encode(path.read_bytes()).decode("ascii")
    return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}}


def _parse[A: Answer](message: anthropic.types.Message, answer_type: type[A]) -> A:
    if message.stop_reason != "end_turn":
        raise ClaudeUnavailable(f"答えが最後まで返らなかった（{message.stop_reason}）")
    texts = [block.text for block in message.content if block.type == "text"]
    try:
        return answer_type.model_validate_json("".join(texts[-1:]))
    except ValidationError as error:
        raise ClaudeUnavailable(f"答えの形が合わない: {error}") from error
