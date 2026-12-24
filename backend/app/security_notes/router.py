from typing import Annotated

from anthropic import AsyncAnthropic
from fastapi import APIRouter, Depends
from fastapi.concurrency import run_in_threadpool

from app.ai_client import get_ai_client
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.property_documents.ownership import OwnProperty
from app.scans.models import Scan
from app.security_notes.assessment import Assessment, assess_openings
from app.security_notes.saved_texts import find_texts, save_texts
from app.security_notes.schemas import SecurityNote, SecurityNotes
from app.security_notes.writing import write_texts
from app.viewing.default_scan import default_scan_of

# 家の弱い所が分かるので、その物件を持つ会社だけに返す
router = APIRouter(
    prefix="/companies/me/properties/{property_id}/security-notes",
    responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND,
)


def assess_own_property(own_property: OwnProperty, session: DatabaseSession) -> Assessment:
    scan = session.get_one(Scan, default_scan_of(own_property).scan_id)
    return assess_openings(session, scan)


OwnAssessment = Annotated[Assessment, Depends(assess_own_property)]


@router.get("", operation_id="listSecurityNotes")
def list_security_notes(assessment: OwnAssessment, session: DatabaseSession) -> SecurityNotes:
    """窓とドアの防犯の指摘を、重い順に返す。重さは、読むたびに、今の値から決める。"""
    return _describe(assessment, find_texts(session, assessment.openings))


@router.post(
    "/texts",
    operation_id="writeSecurityNoteTexts",
    responses={
        502: {"model": ErrorMessage, "description": "AI が文を書けなかった"},
        503: {"model": ErrorMessage, "description": "AI の API キーが設定されていない"},
    },
)
async def write_security_note_texts(
    assessment: OwnAssessment,
    session: DatabaseSession,
    client: Annotated[AsyncAnthropic, Depends(get_ai_client)],
) -> SecurityNotes:
    """まだ文の無い指摘に、文を書いて残す。"""

    def read_texts() -> dict[int, str]:
        texts = find_texts(session, assessment.openings)
        # AI を待つ間、DB の接続を持ち続けない
        session.commit()
        return texts

    texts = await run_in_threadpool(read_texts)
    unwritten = [opening for opening in assessment.openings if opening.opening_id not in texts]
    if unwritten:
        written = await write_texts(client, unwritten)
        await run_in_threadpool(save_texts, session, unwritten, written)
        texts |= written
    return _describe(assessment, texts)


def _describe(assessment: Assessment, texts: dict[int, str]) -> SecurityNotes:
    notes = [
        SecurityNote(
            object_id=opening.object_id,
            name=opening.name,
            severity=opening.severity,
            evidence=opening.evidence,
            text=texts.get(opening.opening_id),
        )
        for opening in assessment.openings
    ]
    return SecurityNotes(notes=notes, unmeasured=assessment.unmeasured)
