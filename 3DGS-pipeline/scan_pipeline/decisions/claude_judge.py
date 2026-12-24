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
from uuid import uuid4

import anthropic
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from scan_pipeline.decisions.point import Answer, Question
from scan_pipeline.errors import PipelineError
from scan_pipeline.records import ApiCall, RecordFile

# 考える分も数えるので、答えの長さよりずっと多くしておく
MAX_TOKENS = 64_000
# 待てば直るかもしれない 4xx。ほかの 4xx は、API キーか設定を直すまで続く
TEMPORARY_STATUS_CODES = {408, 409, 429}


class ClaudeSettings(BaseModel):
    """モデルは答えと費用を左右するので、標準を決めずに、単価と一緒に必ず書いてもらう。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    model: str
    # 0 や nan を許すと、費用がいつまでも上限に達しない
    input_usd_per_million: float = Field(gt=0, allow_inf_nan=False)
    output_usd_per_million: float = Field(gt=0, allow_inf_nan=False)
    max_usd: float = Field(default=50.0, ge=0, allow_inf_nan=False)
    """1 つのスキャンに使ってよい費用。達したら、残りの判断は規則で決める。"""
    effort: Literal["low", "medium", "high", "xhigh", "max"] | None = None
    """どれだけ考えてから答えるか。省くと、モデルの標準になる。"""


class ClaudeUnavailable(Exception):
    """今は Claude の答えを使えない理由。"""

    def __init__(self, reason: str, call_id: str | None = None):
        super().__init__(reason)
        self.call_id = call_id
        """返ってきた答えを使えないときは、その呼び出しの記録の id。"""


@dataclass(frozen=True)
class ClaudeReply[A: Answer]:
    answer: A
    call: ApiCall


class ClaudeJudge:
    def __init__(
        self,
        settings: ClaudeSettings,
        stage_run_id: str,
        calls: RecordFile[ApiCall],
        spent_usd: Callable[[], float],
        create_client: Callable[[], anthropic.Anthropic],
    ):
        self._settings = settings
        self._stage_run_id = stage_run_id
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
        """待てば直るかもしれない失敗なら ClaudeUnavailable を出す。

        API キーや設定を直すまで続く失敗なら、直し方を書いた PipelineError を出す。
        """
        if self._spent_usd() >= self._settings.max_usd:
            raise ClaudeUnavailable(f"費用が上限の {self._settings.max_usd} ドルに達した")
        try:
            # 返事に何分もかかることがある。少しずつ受け取れば、待つ間に接続が切れない
            with self._create_client().messages.stream(
                **self._request(question, answer_type)
            ) as stream:
                message, failure = _receive(stream)
                request_id = stream.request_id
        # 認証の情報がどこにも無いとき、SDK は TypeError を出す
        except (anthropic.AnthropicError, TypeError) as error:
            raise _explain(error) from error
        if message is None and failure is None:
            raise PipelineError(
                "Claude の API ではない所から返事が来ました。"
                "プロキシなど、ネットワークの設定を確かめてください"
            )
        if message is None:
            raise ClaudeUnavailable(f"答えが届かなかった: {failure}") from failure
        call = self._record(label, message, request_id)
        if failure is not None:
            raise ClaudeUnavailable(f"答えの途中で切れた: {failure}", call.id) from failure
        return ClaudeReply(_parse(message, answer_type, call.id), call)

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

    def _record(
        self, label: str, message: anthropic.types.Message, request_id: str | None
    ) -> ApiCall:
        usage = message.usage
        input_usd = usage.input_tokens * self._settings.input_usd_per_million / 1_000_000
        output_usd = usage.output_tokens * self._settings.output_usd_per_million / 1_000_000
        call = ApiCall(
            id=uuid4().hex,
            stage_run_id=self._stage_run_id,
            label=label,
            model=message.model,
            request_id=request_id,
            input_tokens=usage.input_tokens,
            output_tokens=usage.output_tokens,
            usd=round(input_usd + output_usd, 6),
            stop_reason=message.stop_reason,
            created_at=datetime.now(UTC),
        )
        self._calls.append(call)
        return call


def _image_block(path: Path) -> dict[str, Any]:
    media_type, _ = mimetypes.guess_type(path.name)
    data = base64.standard_b64encode(path.read_bytes()).decode("ascii")
    return {"type": "image", "source": {"type": "base64", "media_type": media_type, "data": data}}


def _receive(
    stream: anthropic.MessageStream,
) -> tuple[anthropic.types.Message | None, anthropic.AnthropicError | None]:
    """届いた分の答えと、途中で切れたときの原因を返す。切れても、届いた分の費用はかかる。"""
    message = None
    try:
        for _ in stream:
            message = stream.current_message_snapshot
    except anthropic.AnthropicError as error:
        return message, error
    return message, None


def _explain(error: Exception) -> ClaudeUnavailable | PipelineError:
    """断られたか、送れなかった原因を、待てば直るものと、使う人が直すものに分ける。"""
    reason = f"{type(error).__name__}: {error}"
    if isinstance(error, anthropic.APIConnectionError):
        return ClaudeUnavailable(reason)
    if isinstance(error, anthropic.APIStatusError):
        if error.status_code >= 500 or error.status_code in TEMPORARY_STATUS_CODES:
            return ClaudeUnavailable(reason)
        if error.status_code != 401:
            return PipelineError(
                "設定のファイルの [claude] の model と effort、"
                f"API キーの権限と残高を確かめてください\n{reason}"
            )
    return PipelineError(
        f"環境変数 ANTHROPIC_API_KEY に、使える API キーを入れてください\n{reason}"
    )


def _parse[A: Answer](message: anthropic.types.Message, answer_type: type[A], call_id: str) -> A:
    if message.stop_reason != "end_turn":
        raise ClaudeUnavailable(f"答えが最後まで返らなかった（{message.stop_reason}）", call_id)
    texts = [block.text for block in message.content if block.type == "text"]
    try:
        return answer_type.model_validate_json("".join(texts[-1:]))
    except ValidationError as error:
        raise ClaudeUnavailable(f"答えの形が合わない: {error}", call_id) from error
