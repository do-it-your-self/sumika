import hashlib
import threading
from collections.abc import Iterator
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from pipeline_setup import download as download_module
from pipeline_setup.download import download_verified
from pipeline_setup.errors import SetupError

CONTENT = b"0123456789"
SHA256 = hashlib.sha256(CONTENT).hexdigest()


class Handler(BaseHTTPRequestHandler):
    """/cut では、大きさを伝えたあと、半分だけを送って切る。"""

    def do_GET(self) -> None:
        self.send_response(200)
        self.send_header("Content-Length", str(len(CONTENT)))
        self.end_headers()
        body = CONTENT
        if self.path == "/cut":
            body = CONTENT[:5]
        self.wfile.write(body)

    def log_message(self, *args: object) -> None:
        pass


@pytest.fixture
def server_url() -> Iterator[str]:
    with HTTPServer(("127.0.0.1", 0), Handler) as server:
        thread = threading.Thread(target=server.serve_forever)
        thread.start()
        yield f"http://127.0.0.1:{server.server_port}"
        server.shutdown()
        thread.join()


def test_tells_the_progress(monkeypatch, capsys, work_dir, server_url):
    monkeypatch.setattr(download_module, "CHUNK_BYTES", 2)
    monkeypatch.setattr(download_module, "PROGRESS_BYTES", 4)

    download_verified(f"{server_url}/whole", SHA256, work_dir / "file")

    assert (work_dir / "file").read_bytes() == CONTENT
    assert len(capsys.readouterr().out.splitlines()) == 2


def test_a_cut_download_is_not_reported_as_a_wrong_content(work_dir, server_url):
    with pytest.raises(SetupError, match="途中で切れました（10 バイトのうち 5 バイト）"):
        download_verified(f"{server_url}/cut", SHA256, work_dir / "file")


def test_removes_a_file_with_a_wrong_content(work_dir, server_url):
    with pytest.raises(SetupError, match="SHA-256"):
        download_verified(f"{server_url}/whole", "0" * 64, work_dir / "file")

    assert not (work_dir / "file").exists()
