"""バケットの中のファイルを調べる、スクリプトの共通の部分。"""

from typing import Any


def list_files(client: Any, bucket: str, prefix: str = "") -> dict[str, int]:
    """prefix で始まるファイルの、キーと大きさ。"""
    pages = client.get_paginator("list_objects_v2").paginate(Bucket=bucket, Prefix=prefix)
    return {item["Key"]: item["Size"] for page in pages for item in page.get("Contents", [])}


def describe_files(sizes: dict[str, int]) -> str:
    return f"{len(sizes):,} 件、{sum(sizes.values()):,} バイト"
