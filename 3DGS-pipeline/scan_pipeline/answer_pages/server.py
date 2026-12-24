"""答えるページを、このパソコンの中だけに配り、答えが届くのを待つ。"""

import json
import sys
from collections.abc import Callable
from functools import partial
from http import HTTPStatus
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from threading import Thread
from typing import Any

from scan_pipeline.errors import PipelineError

HOST = "127.0.0.1"
JSON_TYPE = "application/json"


class PageServer(ThreadingHTTPServer):
    # Windows では、これを True にすると、同じポートで 2 つ起動しても失敗せず、答えが混ざる
    allow_reuse_address = sys.platform != "win32"
    daemon_threads = True

    def __init__(
        self, folder: Path, port: int, take_answer: Callable[[dict[str, Any]], str | None]
    ):
        """take_answer は、届いた答えを受け取り、使えなければ、直してほしいことを返す。"""
        self.take_answer = take_answer
        handler = partial(_Handler, directory=str(folder))
        try:
            super().__init__((HOST, port), handler)
        except OSError as error:
            raise PipelineError(
                f"ポート {port} を使えません。--port で、別の番号を指定してください: {error}"
            ) from error

    @property
    def url(self) -> str:
        return f"http://{HOST}:{self.server_port}/"


class _Handler(SimpleHTTPRequestHandler):
    server: PageServer

    def log_message(self, *_args: Any) -> None:
        """1 件ごとの記録は出さない。"""

    def parse_request(self) -> bool:
        """自分のアドレスに宛てた要求だけを受け付ける。

        ほかのサイトが、自分の名前の指す先を 127.0.0.1 に書き換えると、ブラウザーはページの中身を
        そのサイトに渡してしまう。そのときも、宛先にはサイトの名前が付いてくる。
        """
        if not super().parse_request():
            return False
        port = self.server.server_port
        if self.headers.get("Host") not in (f"{HOST}:{port}", f"localhost:{port}"):
            self.send_error(HTTPStatus.MISDIRECTED_REQUEST)
            return False
        return True

    def end_headers(self) -> None:
        # ページは毎回作り直すので、ブラウザーに前のものを使わせない
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self) -> None:
        # ほかの Web サイトから、開いている人のブラウザーを使って答えを送れないようにする
        if self.path != "/answer" or self.headers.get("Content-Type") != JSON_TYPE:
            self.send_error(HTTPStatus.NOT_FOUND)
            return
        body = self.rfile.read(int(self.headers["Content-Length"]))
        fault = self.server.take_answer(json.loads(body))
        status = HTTPStatus.OK
        if fault is not None:
            status = HTTPStatus.BAD_REQUEST
        reply = json.dumps({"fault": fault}, ensure_ascii=False).encode()
        self.send_response(status)
        self.send_header("Content-Type", JSON_TYPE)
        self.send_header("Content-Length", str(len(reply)))
        self.end_headers()
        self.wfile.write(reply)
        if fault is None:
            # serve_forever を動かしているのとは別のスレッドで止めないと、固まる
            Thread(target=self.server.shutdown).start()
