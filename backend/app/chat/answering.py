"""AI の API に質問を送り、答えを、できた所から返す。"""

import logging
from collections.abc import AsyncIterator

from anthropic import APIError, APIStatusError, AsyncAnthropic
from anthropic.types import Message

from app.chat.answer_writer import AnswerWriter
from app.chat.evidence import Evidence
from app.chat.inquiry_suggestion import suggests_inquiry
from app.chat.prompt import SYSTEM_PROMPT, build_messages
from app.chat.schemas import (
    AnswerEnd,
    AnswerEvent,
    AnswerFailure,
    ChatQuestion,
    ChatTurn,
    CircledPlace,
)
from app.settings import settings

logger = logging.getLogger(__name__)

# 1 つの答えに使うトークンの上限。AI が考える分も含む
MAX_TOKENS = 4000

# 400 番台のうち、少し待つと、同じ質問に答えられることがあるもの（時間切れと、混雑）
TEMPORARY_CLIENT_ERRORS = (408, 429)


async def answer_question(
    client: AsyncAnthropic,
    evidence: Evidence,
    question: ChatQuestion,
    history: list[ChatTurn],
    circled: list[CircledPlace],
) -> AsyncIterator[AnswerEvent]:
    writer = AnswerWriter({document.number: document.basis for document in evidence.documents})
    try:
        async with client.messages.stream(
            model=settings.chat_model,
            max_tokens=MAX_TOKENS,
            output_config={"effort": "low"},
            system=SYSTEM_PROMPT,
            messages=build_messages(evidence, question, history, circled),
        ) as stream:
            async for event in stream:
                if event.type == "content_block_start":
                    writer.start_block()
                elif event.type == "text":
                    for piece in writer.add_text(event.text):
                        yield piece
                elif event.type == "citation":
                    for piece in writer.add_bases(evidence.bases_of(event.citation)):
                        yield piece
            message = await stream.get_final_message()
    except APIError as error:
        logger.exception("AI の API から答えを受け取れませんでした")
        yield _failure_of(error)
        return
    for piece in writer.finish():
        yield piece
    yield _ending_of(message, writer)


def _failure_of(error: APIError) -> AnswerFailure:
    if isinstance(error, APIStatusError) and _needs_fixing(error.status_code):
        return AnswerFailure(reason="unavailable")
    return AnswerFailure(reason="busy")


def _needs_fixing(status: int) -> bool:
    """設定や質問の送り方を直すまで、答えられない。

    エラーの種類の欄は、途中のサーバーが返したエラーには無いので、番号で見分ける。
    """
    return 400 <= status < 500 and status not in TEMPORARY_CLIENT_ERRORS


def _ending_of(message: Message, writer: AnswerWriter) -> AnswerEnd | AnswerFailure:
    if message.stop_reason == "refusal":
        return AnswerFailure(reason="refused")
    if message.stop_reason in ("max_tokens", "model_context_window_exceeded"):
        return AnswerFailure(reason="too_long")
    answer = "".join(block.text for block in message.content if block.type == "text")
    if not answer.strip():
        # まれに、何も書かずに終わることがある。もう一度聞くと、答えが返る
        return AnswerFailure(reason="busy")
    suggested = suggests_inquiry(writer.bases, is_left_to_staff=writer.is_left_to_staff)
    return AnswerEnd(answer=answer, suggests_inquiry=suggested)
