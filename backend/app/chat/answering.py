"""AI の API に質問を送り、答えを、できた所から返す。"""

import logging
from collections.abc import AsyncIterator

from anthropic import APIConnectionError, APIError, APIStatusError, AsyncAnthropic
from anthropic.types import Message

from app.chat.answer_writer import AnswerWriter
from app.chat.evidence import Evidence
from app.chat.prompt import SYSTEM_PROMPT, build_messages
from app.chat.schemas import AnswerEnd, AnswerEvent, AnswerFailure, ChatQuestion
from app.settings import settings

logger = logging.getLogger(__name__)

# 1 つの答えに使うトークンの上限。AI が考える分も含む
MAX_TOKENS = 4000

# 少し待つと、同じ質問に答えられることがあるエラー
TEMPORARY_ERRORS = ("rate_limit_error", "overloaded_error", "api_error", "timeout_error")


async def answer_question(
    client: AsyncAnthropic, evidence: Evidence, question: ChatQuestion
) -> AsyncIterator[AnswerEvent]:
    writer = AnswerWriter([document.basis for document in evidence.documents])
    try:
        async with client.messages.stream(
            model=settings.chat_model,
            max_tokens=MAX_TOKENS,
            output_config={"effort": "low"},
            system=SYSTEM_PROMPT,
            messages=build_messages(evidence, question),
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
    yield _ending_of(message)


def _failure_of(error: APIError) -> AnswerFailure:
    if isinstance(error, APIConnectionError):
        return AnswerFailure(reason="busy")
    if isinstance(error, APIStatusError) and error.type in TEMPORARY_ERRORS:
        return AnswerFailure(reason="busy")
    return AnswerFailure(reason="unavailable")


def _ending_of(message: Message) -> AnswerEnd | AnswerFailure:
    if message.stop_reason == "refusal":
        return AnswerFailure(reason="refused")
    if message.stop_reason in ("max_tokens", "model_context_window_exceeded"):
        return AnswerFailure(reason="too_long")
    answer = "".join(block.text for block in message.content if block.type == "text")
    if not answer.strip():
        # まれに、何も書かずに終わることがある。もう一度聞くと、答えが返る
        return AnswerFailure(reason="busy")
    return AnswerEnd(answer=answer)
