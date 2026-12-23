"""一覧（manifest.json）に書かれた成果物を、新しいスキャンとして入れる。"""

from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts.models import Entity
from app.scan_loading.artifacts import Manifest, ManifestScan, ScenePart
from app.scan_loading.entities import SceneEntities
from app.scan_loading.facts import load_facts
from app.scan_loading.files import ScanFiles, ensure_storage_root
from app.scan_loading.objects import load_object_photos, load_objects
from app.scan_loading.photos import load_photos
from app.scan_loading.scene import load_scene
from app.scans.models import Scan


class ScanAlreadyLoaded(Exception):
    """同じキーのスキャンが、もう DB にある。"""


def load_scan(session: Session, manifest_path: Path, data_dir: Path) -> Scan:
    """commit は呼ぶ側が行う。途中で失敗したら、呼ぶ側がすべて取り消す。

    メモや人の入れた値が物の ID を指しているので、読み込んだスキャンは入れ直さない。
    """
    manifest = Manifest.model_validate_json(manifest_path.read_bytes())
    key = manifest.scan.key
    if session.scalar(select(Scan.id).where(Scan.key == key)) is not None:
        raise ScanAlreadyLoaded(
            f"{key} は読み込み済みです。作り直したスキャンは、新しいキーで読み込んでください"
        )
    parts = [
        ScenePart.model_validate_json((manifest_path.parent / name).read_bytes())
        for name in manifest.parts
    ]

    ensure_storage_root(session, data_dir)
    scan = _add_scan(session, manifest.scan)
    entities = SceneEntities(session, scan)
    files = ScanFiles(session, scan, data_dir)
    photos = load_photos(session, scan, entities, files, manifest.files)
    objects = load_objects(session, scan, entities, files, manifest.files)
    load_scene(session, scan, entities, objects, parts)
    load_facts(session, entities, parts, scan.created_at)
    # 物の代表の写真は、採用中の値で決まることがある
    load_object_photos(session, objects, photos, parts)
    return scan


def _add_scan(session: Session, manifest: ManifestScan) -> Scan:
    entity = Entity(type="scan", ref="scan", created_at=datetime.now(UTC))
    session.add(entity)
    session.flush()
    scan = Scan(entity_id=entity.id, created_at=entity.created_at, **manifest.model_dump())
    session.add(scan)
    session.flush()
    entity.scan_id = scan.id
    return scan
