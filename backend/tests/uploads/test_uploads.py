"""ファイルを S3 に置く。本物の S3 にはつながない。"""

from io import BytesIO
from urllib.parse import parse_qs, urlsplit

import pytest

from app.uploads import storage
from app.uploads.storage import DocumentsInBucket, S3Bucket
from tests.conftest import BUCKET

PATH = "properties/1/abc"


@pytest.fixture
def documents(bucket: S3Bucket) -> DocumentsInBucket:
    return DocumentsInBucket(bucket._client, BUCKET)


def test_documents_are_kept_under_their_own_prefix(bucket: S3Bucket, documents: DocumentsInBucket):
    documents.save(PATH, BytesIO(b"%PDF-1.7"), "application/pdf")

    assert bucket.read(f"documents/{PATH}") == b"%PDF-1.7"
    assert not bucket.exists(PATH)
    assert documents.exists(PATH)
    assert documents.read(PATH) == b"%PDF-1.7"
    documents.delete(PATH)
    assert not documents.exists(PATH)
    assert (documents.kind, documents.location) == ("s3", f"s3://{BUCKET}")


def test_document_not_moved_yet_is_still_found(bucket: S3Bucket, documents: DocumentsInBucket):
    bucket.save(PATH, BytesIO(b"old place"), "application/pdf")

    assert documents.exists(PATH)
    assert documents.read(PATH) == b"old place"


def test_deleted_document_does_not_come_back_from_the_old_place(
    bucket: S3Bucket, documents: DocumentsInBucket
):
    for path in (PATH, f"documents/{PATH}"):
        bucket.save(path, BytesIO(b"same"), "application/pdf")

    documents.delete(PATH)

    assert not documents.exists(PATH)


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
