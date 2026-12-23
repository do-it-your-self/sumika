"""種類の一覧を、正本の JSON から DB に入れる。"""

import json
from pathlib import Path

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.database import Base
from app.kinds.models import FactKey, RelationKind

MASTER_DIR = Path(__file__).parent


def sync_kinds(session: Session) -> None:
    """JSON に足した種類と、書き直した説明を DB に反映する。

    JSON から消した種類の行は、使っている事実や関係が残っていることがあるので消さない。
    """
    _upsert(session, FactKey, "fact_keys.json")
    _upsert(session, RelationKind, "relation_kinds.json")


def _upsert(session: Session, model: type[Base], file_name: str) -> None:
    rows = json.loads((MASTER_DIR / file_name).read_text(encoding="utf-8"))
    statement = insert(model).values(rows)
    columns = model.__table__.columns
    session.execute(
        statement.on_conflict_do_update(
            index_elements=[column for column in columns if column.primary_key],
            set_={
                column.name: statement.excluded[column.name]
                for column in columns
                if not column.primary_key
            },
        )
    )
