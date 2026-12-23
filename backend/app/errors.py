"""エラーの返し方。"""

from typing import Any

from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel
from sqlalchemy.exc import DataError
from sqlalchemy.orm import Session

from app.database import Base


class ErrorMessage(BaseModel):
    detail: str


# ルーターの responses に渡すと、画面用の型にもエラーの形が載る
NOT_FOUND: dict[int | str, dict[str, Any]] = {
    404: {"model": ErrorMessage, "description": "指定したものが無い"}
}
UNAUTHORIZED: dict[int | str, dict[str, Any]] = {
    401: {"model": ErrorMessage, "description": "ログインしていない"}
}


def get_or_404[Row: Base](session: Session, model: type[Row], row_id: int) -> Row:
    row = session.get(model, row_id)
    if row is None:
        raise HTTPException(404, f"{model.__tablename__} に ID {row_id} の行はありません")
    return row


async def report_invalid_input(_request: Request, _error: DataError) -> JSONResponse:
    """大きすぎる ID や NUL 文字など、DB が受け付けない値を、入力の誤りとして返す。

    形は、FastAPI が返す 422 にそろえる。どの項目の誤りかは分からないので、loc は空にする。
    """
    detail = {"type": "value_error", "loc": [], "msg": "DB が受け付けない値が入っています"}
    return JSONResponse({"detail": [detail]}, status_code=422)
