"""ファイルを取り、中身が定義のとおりかを確かめる。"""

import hashlib
import http.client
import urllib.request
from pathlib import Path

from pipeline_setup.errors import SetupError

CHUNK_BYTES = 1024 * 1024
PROGRESS_BYTES = 50_000_000
TIMEOUT_SECONDS = 60


def download_verified(url: str, sha256: str, destination: Path) -> None:
    try:
        _download(url, destination)
    except (OSError, http.client.HTTPException) as error:
        raise SetupError(f"{url} を取れませんでした: {error}") from error
    ensure_sha256(destination, sha256)


def has_sha256(path: Path, sha256: str) -> bool:
    with path.open("rb") as file:
        digest = hashlib.file_digest(file, "sha256")
    return digest.hexdigest() == sha256


def ensure_sha256(path: Path, sha256: str) -> None:
    """SHA-256 が定義と違うときは、ファイルを消して止まる。"""
    if not has_sha256(path, sha256):
        path.unlink()
        raise SetupError(f"{path} の中身が、定義の SHA-256 と違います。ファイルは消しました")


def _download(url: str, destination: Path) -> None:
    with (
        urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response,
        destination.open("wb") as file,
    ):
        total = int(response.headers.get("Content-Length", 0))
        received = 0
        reported = 0
        while chunk := response.read(CHUNK_BYTES):
            file.write(chunk)
            received += len(chunk)
            if received - reported >= PROGRESS_BYTES:
                print(f"  {received // 1_000_000} / {total // 1_000_000} MB", flush=True)
                reported = received
    # 途中で切れても、read は例外を出さずに終わる
    if received < total:
        raise SetupError(
            f"{url} が途中で切れました（{total} バイトのうち {received} バイト）。"
            "もう一度動かしてください"
        )
