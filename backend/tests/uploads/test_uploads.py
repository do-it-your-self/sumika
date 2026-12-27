"""ファイルを S3 に置く。本物の S3 にはつながない。"""

from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest

from app.uploads import storage
from app.uploads.storage import S3Bucket
from tests.conftest import BUCKET

PATH = "documents/1/2/abc"


def test_bucket_saves_reads_and_deletes_by_path(bucket: S3Bucket):
    bucket.save(PATH, BytesIO(b"%PDF-1.7"), "application/pdf")

    assert bucket.exists(PATH)
    assert bucket.read(PATH) == b"%PDF-1.7"
    bucket.delete(PATH)
    assert not bucket.exists(PATH)
    assert (bucket.kind, bucket.location) == ("s3", f"s3://{BUCKET}")


def test_url_stays_the_same_for_a_while_and_never_runs_out_soon(
    bucket: S3Bucket, monkeypatch: pytest.MonkeyPatch
):
    now = 1_800_000_000 // storage.SAME_URL_SECONDS * storage.SAME_URL_SECONDS
    monkeypatch.setattr(storage.time, "time", lambda: now)
    first = bucket.make_url("scans/a.sog")
    monkeypatch.setattr(storage.time, "time", lambda: now + storage.SAME_URL_SECONDS - 1)
    assert bucket.make_url("scans/a.sog") == first
    monkeypatch.setattr(storage.time, "time", lambda: now + storage.SAME_URL_SECONDS)
    # 作り直しても、同じ秒のうちは同じ署名になるので、覚えておいた数で確かめる
    before = storage._sign_url.cache_info().misses
    bucket.make_url("scans/a.sog")
    assert storage._sign_url.cache_info().misses == before + 1

    query = parse_qs(urlsplit(first).query)
    assert query["X-Amz-Algorithm"] == ["AWS4-HMAC-SHA256"]
    assert int(query["X-Amz-Expires"][0]) == 2 * storage.SAME_URL_SECONDS
