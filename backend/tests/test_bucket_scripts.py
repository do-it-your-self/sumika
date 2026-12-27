"""バケットにスキャンを置くスクリプトと、資料を documents/ に移すスクリプト。"""

from dataclasses import dataclass
from io import BytesIO
from pathlib import Path
from typing import Any

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.memos.models import Memo
from app.properties.models import PropertyImage
from app.property_documents.models import PropertyDocument, PropertyDocumentFile
from app.property_documents.thumbnails import thumbnail_path
from app.scan_loading.load import load_scan
from app.scans.models import FileRef
from app.uploads.storage import S3Bucket
from app.uploads.storage_roots import ensure_storage_root
from app.users.models import User
from scripts import move_documents
from scripts.bucket_files import list_files
from scripts.move_documents import copy_documents, delete_originals
from scripts.upload_scan import upload_scan
from tests.conftest import BUCKET
from tests.sample_artifacts import PHOTOS, VERSION, write_sample_artifacts
from tests.sample_property import property_scan, save_property
from tests.sample_scan import NOW, SampleScan, save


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


@dataclass
class OldFiles:
    """前の場所（バケットの直下）にファイルがある、資料、物件の画像、メモ。"""

    property_id: int
    document_id: int
    file: PropertyDocumentFile
    image: PropertyImage
    memo: Memo

    @property
    def paths(self) -> list[str]:
        return [self.file.path, self.image.path, self.memo.thumbnail_path]


@pytest.fixture
def old_files(session: Session, bucket: S3Bucket, sample: SampleScan, owner: Company) -> OldFiles:
    house = save_property(session, owner, [property_scan(session, sample.scan)])
    ensure_storage_root(session, bucket)
    document = PropertyDocument(property_id=house.id, title="図面", created_at=NOW, updated_at=NOW)
    file = PropertyDocumentFile(
        original_name="1階.pdf",
        content_type="application/pdf",
        bytes=1,
        path=f"properties/{house.id}/a",
        root=bucket.location,
        position=1,
        uploaded_at=NOW,
    )
    document.files.append(file)
    save(session, document)
    image = PropertyImage(
        property_id=house.id, path=f"property-images/{house.id}/b", root=bucket.location
    )
    memo = Memo(
        user_id=save(session, User(cognito_sub="person-1")).id,
        property_scan_id=house.scans[0].id,
        strokes=[],
        anchor=[0, 0, 0],
        viewpoint={},
        thumbnail_path=f"memos/{house.id}/c",
        root=bucket.location,
        created_at=NOW,
    )
    save(session, image)
    save(session, memo)
    session.commit()
    old = OldFiles(house.id, document.id, file, image, memo)
    for path in (*old.paths, thumbnail_path(file.path)):
        bucket.save(path, BytesIO(path.encode()), "image/jpeg")
    return old


def test_documents_are_moved_in_two_steps(session: Session, bucket: S3Bucket, old_files: OldFiles):
    client = bucket._client
    bucket.save("scans/d", BytesIO(b"scan"), "image/jpeg")
    # ほかの DB だけが使っているファイル
    bucket.save("properties/9/unknown", BytesIO(b"unknown"), "image/jpeg")
    before = list_files(client, BUCKET)
    old_paths = old_files.paths

    copy_documents(session, client, BUCKET, dry_run=True)
    assert (list_files(client, BUCKET), old_files.paths) == (before, old_paths)
    with pytest.raises(RuntimeError, match="先に copy"):
        delete_originals(session, client, BUCKET, dry_run=False)
    assert list_files(client, BUCKET) == before

    copy_documents(session, client, BUCKET, dry_run=False)
    session.expire_all()
    folder = f"documents/{old_files.property_id}"
    new_paths = [f"{folder}/{old_files.document_id}/a", f"{folder}/images/b", f"{folder}/memos/c"]
    assert old_files.paths == new_paths
    assert [bucket.read(path) for path in new_paths] == [path.encode() for path in old_paths]
    assert client.head_object(Bucket=BUCKET, Key=new_paths[0])["ContentType"] == "image/jpeg"
    assert before.keys() < list_files(client, BUCKET).keys()

    delete_originals(session, client, BUCKET, dry_run=True)
    assert before.keys() < list_files(client, BUCKET).keys()
    delete_originals(session, client, BUCKET, dry_run=False)
    assert set(list_files(client, BUCKET)) == {
        *new_paths,
        f"{new_paths[0]}-thumbnail",
        "scans/d",
        "properties/9/unknown",
    }


def test_move_goes_on_from_where_it_stopped(
    session: Session, bucket: S3Bucket, old_files: OldFiles, monkeypatch: pytest.MonkeyPatch
):
    client = bucket._client
    copy_file = move_documents.copy_file

    def stop_at_the_image(client: Any, bucket: str, old: str, new: str) -> None:
        if "/images/" in new:
            raise ConnectionError
        copy_file(client, bucket, old, new)

    monkeypatch.setattr(move_documents, "copy_file", stop_at_the_image)
    with pytest.raises(ConnectionError):
        copy_documents(session, client, BUCKET, dry_run=False)
    session.expire_all()
    # 途中でも、どのパスからも読める
    assert all(bucket.exists(path) for path in old_files.paths)
    assert old_files.file.path.startswith("documents/")
    assert old_files.image.path.startswith("property-images/")

    monkeypatch.setattr(move_documents, "copy_file", copy_file)
    copy_documents(session, client, BUCKET, dry_run=False)
    session.expire_all()
    assert all(path.startswith("documents/") for path in old_files.paths)


def test_file_deleted_while_copying_does_not_come_back(
    session: Session, bucket: S3Bucket, old_files: OldFiles, monkeypatch: pytest.MonkeyPatch
):
    client = bucket._client
    copy_file = move_documents.copy_file
    image_id = old_files.image.id

    def delete_after_copying(client: Any, bucket: str, old: str, new: str) -> None:
        copy_file(client, bucket, old, new)
        session.execute(delete(PropertyImage).where(PropertyImage.id == image_id))

    monkeypatch.setattr(move_documents, "copy_file", delete_after_copying)
    copy_documents(session, client, BUCKET, dry_run=False)

    assert not [path for path in list_files(client, BUCKET, "documents/") if "/images/" in path]
