import json
from collections.abc import Iterator
from http.client import HTTPConnection
from pathlib import Path
from threading import Thread
from typing import Any

import pytest

from scan_pipeline.answer_pages.server import HOST, PageServer
from scan_pipeline.errors import PipelineError


class Opened:
    """ページを配っている間に、答えを送る。"""

    def __init__(self, folder: Path):
        self.taken: list[dict[str, Any]] = []
        self.server = PageServer(folder, 0, self.take)
        self.serving = Thread(target=self.server.serve_forever)
        self.serving.start()

    def take(self, answer: dict[str, Any]) -> str | None:
        self.taken.append(answer)
        return answer.get("fault")

    def ask(
        self,
        method: str,
        path: str,
        body: bytes | None = None,
        kind: str = "application/json",
        host: str = HOST,
    ) -> tuple[int, dict[str, str], bytes]:
        connection = HTTPConnection(HOST, self.server.server_port, timeout=10)
        headers = {"Content-Type": kind, "Host": f"{host}:{self.server.server_port}"}
        connection.request(method, path, body, headers)
        reply = connection.getresponse()
        return reply.status, dict(reply.getheaders()), reply.read()


@pytest.fixture
def opened(work_dir: Path) -> Iterator[Opened]:
    (work_dir / "pages").mkdir()
    (work_dir / "pages" / "index.html").write_text("ページ", encoding="utf-8")
    (work_dir / "secret.txt").write_text("外のファイル", encoding="utf-8")
    opened = Opened(work_dir / "pages")
    yield opened
    opened.server.shutdown()
    opened.server.server_close()
    opened.serving.join()


def test_shows_only_what_is_in_the_folder(opened: Opened) -> None:
    status, headers, body = opened.ask("GET", "/")
    assert (status, body.decode()) == (200, "ページ")
    # 作り直したページの代わりに、前のものを見せない
    assert headers["Cache-Control"] == "no-store"
    assert opened.ask("GET", "/../secret.txt")[0] == 404


def test_closes_when_an_answer_is_taken(opened: Opened) -> None:
    status, _, body = opened.ask("POST", "/answer", json.dumps({"keep": [1]}).encode())
    assert (status, json.loads(body)) == (200, {"fault": None})
    opened.serving.join(timeout=10)
    assert not opened.serving.is_alive()
    assert opened.taken == [{"keep": [1]}]


def test_waits_for_another_answer_when_one_cannot_be_used(opened: Opened) -> None:
    answer = json.dumps({"fault": "角が足りません"}).encode()
    status, _, body = opened.ask("POST", "/answer", answer)
    assert (status, json.loads(body)) == (400, {"fault": "角が足りません"})
    opened.serving.join(timeout=1)
    assert opened.serving.is_alive()


@pytest.mark.parametrize(("path", "kind"), [("/answer", "text/plain"), ("/", "application/json")])
def test_an_answer_from_another_site_is_not_taken(opened: Opened, path: str, kind: str) -> None:
    """ほかのサイトのページは、JSON だと名乗っては送れない。"""
    assert opened.ask("POST", path, b"{}", kind)[0] == 404
    assert opened.taken == []


@pytest.mark.parametrize(("method", "path"), [("GET", "/"), ("HEAD", "/"), ("POST", "/answer")])
def test_a_name_that_was_pointed_here_is_refused(opened: Opened, method: str, path: str) -> None:
    """ほかのサイトの名前の指す先が、このパソコンに書き換えられていても、応えない。"""
    status, _, body = opened.ask(method, path, b"{}", host="evil.example")
    assert status == 421
    assert "ページ" not in body.decode()
    assert opened.taken == []


def test_the_page_opens_as_localhost_too(opened: Opened) -> None:
    assert opened.ask("GET", "/", host="localhost")[0] == 200


def test_a_port_in_use_is_pointed_out(opened: Opened, work_dir: Path) -> None:
    with pytest.raises(PipelineError, match="--port"):
        PageServer(work_dir / "pages", opened.server.server_port, opened.take)
