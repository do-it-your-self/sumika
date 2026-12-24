"""エラーの返し方。"""

from typing import Any

from fastapi import HTTPException, Request
from fastapi.exceptions import RequestValidationError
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
FORBIDDEN: dict[int | str, dict[str, Any]] = {
    403: {"model": ErrorMessage, "description": "ログインしていても、この役では使えない"}
}


def get_or_404[Row: Base](session: Session, model: type[Row], row_id: int) -> Row:
    row = session.get(model, row_id)
    if row is None:
        raise HTTPException(404, f"{model.__tablename__} に ID {row_id} の行はありません")
    return row


async def report_validation_error(_request: Request, error: RequestValidationError) -> JSONResponse:
    """どの項目が、なぜ誤りかを返す。

    FastAPI の標準の応答と違い、元の入力は載せない。NaN のように、JSON にできない値があるため。
    """
    detail = [{name: item[name] for name in ("type", "loc", "msg")} for item in error.errors()]
    return JSONResponse({"detail": detail}, status_code=422)


async def report_invalid_input(
    _request: Request, _error: DataError | UnicodeEncodeError
) -> JSONResponse:
    """大きすぎる ID や NUL 文字など、DB が受け付けない値を、入力の誤りとして返す。

    形は、report_validation_error の応答にそろえる。どの項目の誤りかは分からないので、
    loc は空にする。
    """
    detail = {"type": "value_error", "loc": [], "msg": "DB が受け付けない値が入っています"}
    return JSONResponse({"detail": [detail]}, status_code=422)


async def report_unencodable_text(request: Request, error: UnicodeEncodeError) -> JSONResponse:
    """対になっていないサロゲート文字を、入力の誤りとして返す。

    UTF-8 に変換できないのはこの文字だけで、DB には保存できないので、入力から来たと分かる。
    チャットの AI の答えに入っていたときは、応答を返し始めたあとに失敗するので、ここには来ない。
    ほかの文字コードで失敗したときは、サーバー側の誤りかもしれないので、500 のままにする。
    """
    if error.encoding != "utf-8":
        raise error
    return await report_invalid_input(request, error)
