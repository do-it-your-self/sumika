"""エラーの返し方。"""

from typing import Any

from fastapi import HTTPException
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.database import Base


class ErrorMessage(BaseModel):
    detail: str


# ルーターの responses に渡すと、画面用の型にもエラーの形が載る
NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorMessage, "description": "指定したものが無い"}
}


def get_or_404[Row: Base](session: Session, model: type[Row], row_id: int) -> Row:
    row = session.get(model, row_id)
    if row is None:
        raise HTTPException(404, f"{model.__tablename__} に ID {row_id} の行はありません")
    return row
