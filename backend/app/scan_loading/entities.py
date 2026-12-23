"""スキャンの中のもの（entities）を入れ、成果物の中での名前（ref）で引けるようにする。"""

from sqlalchemy.orm import Session

from app.facts.models import Entity
from app.kinds.schemas import EntityType
from app.scans.models import Scan


class SceneEntities:
    def __init__(self, session: Session, scan: Scan) -> None:
        self._session = session
        self._scan = scan
        self._by_ref = {"scan": session.get_one(Entity, scan.entity_id)}

    def __contains__(self, ref: str) -> bool:
        return ref in self._by_ref

    def __getitem__(self, ref: str) -> Entity:
        if ref not in self._by_ref:
            raise ValueError(f"{ref} は、このスキャンにありません")
        return self._by_ref[ref]

    def add(self, entity_type: EntityType, ref: str) -> Entity:
        """番号（id）は、呼ぶ側が flush すると付く。"""
        if ref in self._by_ref:
            raise ValueError(f"{ref} が 2 つあります")
        entity = Entity(
            scan_id=self._scan.id, type=entity_type, ref=ref, created_at=self._scan.created_at
        )
        self._session.add(entity)
        self._by_ref[ref] = entity
        return entity
