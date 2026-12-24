"""AI が書いた指摘の文を、残して読み直す。"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.security_notes.assessment import AssessedOpening
from app.security_notes.models import SecurityNoteText


def basis_of(opening: AssessedOpening) -> str:
    """AI に渡す根拠。これが変わったら、前に書いた文は使わない。"""
    return "\n".join([opening.name, f"重さ：{opening.severity}", *opening.evidence])


def find_texts(session: Session, openings: list[AssessedOpening]) -> dict[int, str]:
    """今の根拠から書いた文を、窓とドアの ID で引けるようにして返す。"""
    bases = {opening.opening_id: basis_of(opening) for opening in openings}
    rows = session.scalars(select(SecurityNoteText).where(SecurityNoteText.opening_id.in_(bases)))
    return {row.opening_id: row.text for row in rows if row.basis == bases[row.opening_id]}


def save_texts(session: Session, openings: list[AssessedOpening], texts: dict[int, str]) -> None:
    now = datetime.now(UTC)
    for opening in openings:
        if opening.opening_id not in texts:
            continue
        written = {
            "basis": basis_of(opening),
            "text": texts[opening.opening_id],
            "created_at": now,
        }
        # 2 人が同時に開くと、同じ文を 2 回書くことがある。あとの文を残す
        session.execute(
            insert(SecurityNoteText)
            .values(opening_id=opening.opening_id, **written)
            .on_conflict_do_update(index_elements=["opening_id"], set_=written)
        )
    session.commit()
