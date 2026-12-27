"""バケットにスキャンを置くスクリプトと、資料を documents/ に移すスクリプト。"""

from io import BytesIO
from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.scan_loading.load import load_scan
from app.scans.models import FileRef
from app.uploads.storage import S3Bucket
from scripts.bucket_files import list_files
from scripts.move_documents import copy_documents, delete_originals
from scripts.upload_scan import upload_scan
from tests.conftest import BUCKET
from tests.sample_artifacts import PHOTOS, VERSION, write_sample_artifacts


def test_only_what_viewing_needs_is_uploaded(session: Session, bucket: S3Bucket, image_dir: Path):
    artifacts = write_sample_artifacts(image_dir)
    artifacts.photo("unused.jpg").write_bytes(b"unused")
    client = bucket._client
    arguments = (client, BUCKET, artifacts.manifest, image_dir)

    upload_scan(*arguments, dry_run=True)
    assert list_files(client, BUCKET) == {}
    upload_scan(*arguments, dry_run=False)

    placed = list_files(client, BUCKET)
    parts = ("manifest", "levels", "openings", "object-photos", "judgements")
    assert set(placed) == {
        f"{VERSION}/splat/sample.sog",
        f"{VERSION}/splat/splat-labels.bin",
        f"{VERSION}/splat/splat-labels-objects.bin",
        f"{VERSION}/splat/splat-labels.json",
        f"{PHOTOS}/images/000010.jpg",
        f"{PHOTOS}/images/000020.jpg",
        *(f"{VERSION}/scene/{name}.json" for name in parts),
    }
    # API が読むパスと、置いた所が同じ
    load_scan(session, artifacts.manifest, image_dir)
    used = select(FileRef.path).where(FileRef.role.not_in(["colmap_model", "frames_csv"]))
    assert set(session.scalars(used)) <= set(placed)


def test_upload_goes_on_from_where_it_stopped(bucket: S3Bucket, image_dir: Path):
    artifacts = write_sample_artifacts(image_dir)
    client = bucket._client
    upload_scan(client, BUCKET, artifacts.manifest, image_dir, dry_run=False)
    splat, photo = f"{VERSION}/splat/sample.sog", f"{PHOTOS}/images/000010.jpg"
    kept = client.head_object(Bucket=BUCKET, Key=splat)["LastModified"]
    bucket.delete(photo)
    bucket.save(f"{PHOTOS}/images/000020.jpg", BytesIO(b"half"), "image/jpeg")

    upload_scan(client, BUCKET, artifacts.manifest, image_dir, dry_run=False)

    assert client.head_object(Bucket=BUCKET, Key=splat)["LastModified"] == kept
    assert bucket.read(photo) == b"000010.jpg"
    assert bucket.read(f"{PHOTOS}/images/000020.jpg") == b"000020.jpg"


def test_documents_are_moved_in_two_steps(bucket: S3Bucket):
    client = bucket._client
    for path in ("properties/1/a", "property-images/1/b", "memos/1/c", "scans/d", "documents/e"):
        bucket.save(path, BytesIO(path.encode()), "image/jpeg")
    before = list_files(client, BUCKET)

    copy_documents(client, BUCKET, dry_run=True)
    assert list_files(client, BUCKET) == before
    with pytest.raises(RuntimeError, match="消しません"):
        delete_originals(client, BUCKET, dry_run=False)
    assert list_files(client, BUCKET) == before

    copy_documents(client, BUCKET, dry_run=False)
    copied = client.head_object(Bucket=BUCKET, Key="documents/properties/1/a")
    assert copied["ContentType"] == "image/jpeg"
    delete_originals(client, BUCKET, dry_run=True)
    assert set(before) < set(list_files(client, BUCKET))
    delete_originals(client, BUCKET, dry_run=False)

    assert set(list_files(client, BUCKET)) == {
        "documents/properties/1/a",
        "documents/property-images/1/b",
        "documents/memos/1/c",
        "documents/e",
        "scans/d",
    }
