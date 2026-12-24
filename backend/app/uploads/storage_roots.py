"""アップロードの置き場所を、DB の保存先の一覧に入れる。"""

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.scans.models import StorageRoot
from app.uploads.storage import LocalFolder, S3Bucket


def ensure_storage_root(session: Session, storage: LocalFolder | S3Bucket) -> None:
    """置き場所ごとに 1 行。途中で S3 に切り替えても、前のファイルの場所が分かる。"""
    root = {"name": storage.location, "storage": storage.kind, "location": storage.location}
    session.execute(insert(StorageRoot).values(root).on_conflict_do_nothing())
