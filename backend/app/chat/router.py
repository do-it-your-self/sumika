from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, datetime
from io import BytesIO
from typing import Annotated

from anthropic import AsyncAnthropic
from fastapi import APIRouter, Depends, HTTPException
from fastapi.concurrency import run_in_threadpool
from fastapi.sse import EventSourceResponse

from app.ai_client import get_ai_client
from app.authentication.access_token import AccessTokenClaims, verify_access_token
from app.chat.answering import answer_question
from app.chat.circled_places import name_circled_places
from app.chat.documents import read_documents
from app.chat.evidence import Evidence
from app.chat.measurements import describe_measurements
from app.chat.prompt import PICTURE_TYPE
from app.chat.rooms_in_house import describe_rooms
from app.chat.schemas import (
    AnswerBasis,
    AnswerEnd,
    AnswerEvent,
    AnswerText,
    ChatQuestion,
    CircledPlace,
    ConversationSaved,
)
from app.chat.section_search import narrow_down
from app.conversations.recording import AnswerRecord, Recorder
from app.database import DatabaseSession
from app.errors import NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.scans.models import Scan
from app.uploads.content_types import detect_content_type
from app.viewing.default_scan import default_scan_of
from app.viewing.viewable_properties import ViewableProperty, is_owner

router = APIRouter()

# 画面の絵と、長い会話が入る大きさ
MAX_QUESTION_BYTES = 4_000_000


def collect_evidence(
    chosen: ViewableProperty, claims: AccessTokenClaims, session: DatabaseSession
) -> Evidence:
    """答えを返し始める前に、DB から要るものをすべて読む。返している間は、DB の接続を持たない。"""
    shown = default_scan_of(chosen)
    scan = session.get_one(Scan, shown.scan_id)
    documents = read_documents(session, chosen, can_open_files=is_owner(claims, chosen, session))
    measurements = describe_measurements(session, scan) + describe_rooms(session, shown)
    return Evidence(documents, measurements)


@dataclass(frozen=True)
class CheckedQuestion:
    question: ChatQuestion
    circled: list[CircledPlace]


def check_question(
    question: ChatQuestion,
    chosen: ViewableProperty,
    evidence: Annotated[Evidence, Depends(collect_evidence)],
    session: DatabaseSession,
) -> CheckedQuestion:
    """囲んだ物が、この家にあることと、絵の種類を、AI に質問する前に確かめる。"""
    screen = question.screen
    if screen is None:
        return CheckedQuestion(question, [])
    if detect_content_type(BytesIO(screen.picture)) != PICTURE_TYPE:
        raise HTTPException(415, "画面の絵は、JPEG の画像にしてください")
    scan_id = default_scan_of(chosen).scan_id
    circled = name_circled_places(session, scan_id, evidence.measurements, screen.circles)
    return CheckedQuestion(question, circled)


@router.post(
    "/properties/{property_id}/chat",
    operation_id="askAboutHouse",
    max_body_size=MAX_QUESTION_BYTES,
    # AI の利用には費用がかかるので、ログインした人だけに答える
    dependencies=[Depends(verify_access_token)],
    response_class=EventSourceResponse,
    responses={
        **UNAUTHORIZED,
        **NOT_FOUND,
        413: {"model": ErrorMessage, "description": "画面の絵や会話が大きすぎる"},
        415: {"model": ErrorMessage, "description": "画面の絵が JPEG ではない"},
        503: {"model": ErrorMessage, "description": "チャットの API キーが設定されていない"},
    },
)
async def ask_about_house(
    checked: Annotated[CheckedQuestion, Depends(check_question)],
    evidence: Annotated[Evidence, Depends(collect_evidence)],
    recorder: Recorder,
    client: Annotated[AsyncAnthropic, Depends(get_ai_client)],
) -> AsyncIterator[AnswerEvent]:
    """家についての質問に、物件の資料、スキャンで測った値、会社が描いた部屋を根拠にして答える。

    画面を囲んだ質問には、囲んだ画面の絵も見て答える。

    答えは、できた所から少しずつ返す。最後まで答えたら、質問と答えを会話に残す。
    """
    question, circled = checked.question, checked.circled
    asked_at = datetime.now(UTC)
    record = AnswerRecord()
    relevant = await narrow_down(client, evidence, question)
    async for event in answer_question(client, relevant, question, circled):
        if isinstance(event, (AnswerText, AnswerBasis)):
            record.add(event)
        if isinstance(event, AnswerEnd):
            conversation_id = await run_in_threadpool(
                recorder.record, question, circled, asked_at, event.answer, record
            )
            yield ConversationSaved(conversation_id=conversation_id)
        yield event
