from collections.abc import Iterator

import pytest
from fastapi import FastAPI
from fastapi.responses import StreamingResponse
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.exc import InvalidRequestError
from starlette.types import Message, Receive, Scope, Send

from app.database import DatabaseSession, engine
from app.main import app


def test_connection_is_returned_before_the_response_is_sent():
    connections_in_use = set()

    async def watched_app(scope: Scope, receive: Receive, send: Send) -> None:
        async def watched_send(message: Message) -> None:
            connections_in_use.add(engine.pool.checkedout())
            await send(message)

        await app(scope, receive, watched_send)

    assert TestClient(watched_app).get("/api/fact-keys").status_code == 200
    assert connections_in_use == {0}


def test_closed_session_is_not_usable_while_the_response_is_sent():
    """使えてしまうと、接続を借り直したまま、少しずつ送り続けることになる。"""
    streaming_app = FastAPI()

    @streaming_app.get("/", response_class=StreamingResponse)
    def stream(session: DatabaseSession) -> Iterator[str]:
        yield str(session.scalar(text("SELECT 1")))

    with pytest.raises(InvalidRequestError):
        TestClient(streaming_app).get("/")
