"""ファイルの種類を、名前ではなく中身の先頭で見分ける。"""

import re
from typing import BinaryIO

HEAD_BYTES = 1024
SIGNATURES = {
    # PDF は、先頭に余分なデータが付いていても開ける
    "application/pdf": re.compile(rb".*?%PDF-", re.DOTALL),
    "image/jpeg": re.compile(rb"\xff\xd8\xff"),
    "image/png": re.compile(rb"\x89PNG\r\n\x1a\n"),
    "image/webp": re.compile(rb"RIFF.{4}WEBP", re.DOTALL),
}


def detect_content_type(content: BinaryIO) -> str | None:
    """PDF でも画像でもなければ None。"""
    head = content.read(HEAD_BYTES)
    content.seek(0)
    for content_type, signature in SIGNATURES.items():
        if signature.match(head):
            return content_type
    return None
