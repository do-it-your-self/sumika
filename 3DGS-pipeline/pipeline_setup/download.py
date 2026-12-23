"""ファイルを取り、中身が定義のとおりかを確かめる。"""

import hashlib
import urllib.request
from pathlib import Path

from pipeline_setup.errors import SetupError

CHUNK_BYTES = 1024 * 1024
TIMEOUT_SECONDS = 60


def download_verified(url: str, sha256: str, destination: Path) -> None:
    """SHA-256 が定義と違うときは、取ったファイルを消して止まる。"""
    digest = hashlib.sha256()
    try:
        with (
            urllib.request.urlopen(url, timeout=TIMEOUT_SECONDS) as response,
            destination.open("wb") as file,
        ):
            while chunk := response.read(CHUNK_BYTES):
                file.write(chunk)
                digest.update(chunk)
    except OSError as error:
        raise SetupError(f"{url} を取れませんでした: {error}") from error
    if digest.hexdigest() != sha256:
        destination.unlink()
        raise SetupError(f"{url} の中身が、定義の SHA-256 と違います")
