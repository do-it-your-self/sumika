"""物件の階。どの階かは、床の高さ（メートル）で表す。"""

from collections.abc import Sequence

from fastapi import HTTPException
from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.floors.floor_detection import detect_floors
from app.objects.models import Label, SplatFlagSet
from app.properties.models import PropertyScan
from app.scans.models import FileRef
from app.scans.stored_files import read_scan_file
from app.uploads.storage import LocalFolder, S3Bucket

# 床の高さの差がこれ（メートル）より小さければ、同じ階とみなす
SAME_FLOOR_RANGE = 0.5


def find_floor_heights(
    session: Session, storage: LocalFolder | S3Bucket, shown: PropertyScan
) -> list[float]:
    """低い順に返す。

    まだ階の無い物件では、家の 3DGS から判定して保存する。
    判定には数秒かかるので、物件ごとに 1 回だけにする。保存するときに commit する。
    """
    if shown.floor_heights_m is None:
        detected = _detect_floor_heights(session, storage, shown)
        if detected is None:
            return []
        # 判定している間に会社が直した階は、上書きしない
        session.execute(
            update(PropertyScan)
            .where(PropertyScan.id == shown.id, PropertyScan.floor_heights_m.is_(None))
            .values(floor_heights_m=detected)
        )
        session.commit()
        session.refresh(shown)
    return shown.floor_heights_m or []


def find_same_floor(floor_heights: Sequence[float], height: float) -> float | None:
    """height と同じ階とみなせる、一番近い階。"""
    near = [floor for floor in floor_heights if abs(floor - height) < SAME_FLOOR_RANGE]
    return min(near, key=lambda floor: abs(floor - height), default=None)


def align_to_floor(floor_heights: Sequence[float], height: float) -> float:
    """保存してある間取り図や部屋の高さを、今の階の高さにそろえる。どの階でもなければ、変えない。"""
    same = find_same_floor(floor_heights, height)
    if same is None:
        return height
    return same


def _detect_floor_heights(
    session: Session, storage: LocalFolder | S3Bucket, shown: PropertyScan
) -> list[float] | None:
    """床のラベルが無い家では空。ファイルが保存先に無ければ、あとで判定できるように None。"""
    found = session.execute(
        select(SplatFlagSet.labels_file_id, Label.label_id)
        .join(Label, Label.label_set_id == SplatFlagSet.label_set_id)
        .where(SplatFlagSet.splat_file_id == shown.splat_file_id, Label.name == "floor")
        .order_by(SplatFlagSet.id.desc())
    ).first()
    if found is None:
        return []
    labels_file_id, floor_label = found
    try:
        splat = read_scan_file(storage, session.get_one(FileRef, shown.splat_file_id))
        labels = read_scan_file(storage, session.get_one(FileRef, labels_file_id))
    except HTTPException:
        return None
    return detect_floors(splat, labels, floor_label)
