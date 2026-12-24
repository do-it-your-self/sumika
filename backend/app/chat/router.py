from collections.abc import AsyncIterator
from datetime import UTC, datetime
from functools import cache
from typing import Annotated

from anthropic import AsyncAnthropic, Timeout
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse

from app.authentication.access_token import verify_access_token
from app.chat.answering import answer_question
from app.chat.documents import read_documents
from app.chat.evidence import Evidence
from app.chat.measurements import describe_measurements
from app.chat.schemas import (
    AnswerBasis,
    AnswerEnd,
    AnswerEvent,
    AnswerText,
    ChatQuestion,
    ConversationSaved,
)
from app.chat.section_search import narrow_down
from app.conversations.recording import AnswerRecord, Recorder
from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.scans.models import Scan
from app.settings import settings
from app.viewing.default_scan import default_scan_of
from app.viewing.viewable_properties import ViewableProperty

router = APIRouter()

# つながるまでと、つながったあとに何も届かないときに、待つ長さ（秒）
AI_TIMEOUT = Timeout(60, connect=5)


@cache
def get_ai_client() -> AsyncAnthropic:
    api_key = settings.anthropic_api_key.get_secret_value()
    if not api_key:
        raise HTTPException(503, "チャットに使う API キーが設定されていません")
    return AsyncAnthropic(api_key=api_key, timeout=AI_TIMEOUT)


def collect_evidence(chosen: ViewableProperty, session: DatabaseSession) -> Evidence:
    """答えを返し始める前に、DB から要るものをすべて読む。返している間は、DB の接続を持たない。"""
    scan = session.get_one(Scan, default_scan_of(chosen).scan_id)
    return Evidence(read_documents(session, chosen), describe_measurements(session, scan))


@router.post(
    "/properties/{property_id}/chat",
    operation_id="askAboutHouse",
    # AI の利用には費用がかかるので、ログインした人だけに答える
    dependencies=[Depends(verify_access_token)],
    response_class=EventSourceResponse,
    responses={
        **UNAUTHORIZED,
        **NOT_FOUND,
        503: {"model": ErrorMessage, "description": "チャットの API キーが設定されていない"},
    },
)
async def ask_about_house(
    question: ChatQuestion,
    evidence: Annotated[Evidence, Depends(collect_evidence)],
    recorder: Recorder,
    client: Annotated[AsyncAnthropic, Depends(get_ai_client)],
) -> AsyncIterator[AnswerEvent]:
    """家についての質問に、物件の資料と、スキャンで測った値を根拠にして答える。

    答えは、できた所から少しずつ返す。最後まで答えたら、質問と答えを会話に残す。
    """
    asked_at = datetime.now(UTC)
    record = AnswerRecord()
    relevant = await narrow_down(client, evidence, question)
    async for event in answer_question(client, relevant, question):
        if isinstance(event, (AnswerText, AnswerBasis)):
            record.add(event)
        if isinstance(event, AnswerEnd):
            conversation_id = await run_in_threadpool(
                recorder.record, question, asked_at, event.answer, record
            )
            yield ConversationSaved(conversation_id=conversation_id)
        yield event
