"""物が、家の Splat のどの粒でできているか。"""

from collections import defaultdict
from collections.abc import Iterator

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.objects.models import Label, SceneObject, SplatFlagSet
from app.scans.models import FileRef
from app.scans.stored_files import read_scan_file
from app.uploads.storage import LocalFolder, S3Bucket

# 粒の印のファイルには、粒ごとに、物の番号が 2 バイト（リトルエンディアン）で並ぶ
BYTES_PER_SPLAT = 2


def get_objects_file(session: Session, chosen: SceneObject) -> FileRef:
    """粒の印のファイル。"""
    flag_set = session.get_one(SplatFlagSet, chosen.flag_set_id)
    return session.get_one(FileRef, flag_set.objects_file_id)


def find_splats_of(
    session: Session, storage: LocalFolder | S3Bucket, chosen: SceneObject
) -> list[int]:
    """物の粒の番号（Splat の中での並び順）を、小さい順に返す。"""
    object_numbers = read_scan_file(storage, get_objects_file(session, chosen))
    return list(_find_number(object_numbers, chosen.local_id))


def find_object_covering(
    session: Session, storage: LocalFolder | S3Bucket, scan_id: int, splats: list[tuple[int, float]]
) -> SceneObject | None:
    """光線を一番多く遮った物。壁や床が一番多く遮っていれば None。

    splats は、光線を遮った粒の番号と、遮った量。何の粒か分からないものは、数えない。
    """
    flag_set = session.scalars(select(SplatFlagSet).where(SplatFlagSet.scan_id == scan_id)).first()
    if flag_set is None:
        return None
    object_numbers = read_scan_file(storage, session.get_one(FileRef, flag_set.objects_file_id))
    label_ids = read_scan_file(storage, session.get_one(FileRef, flag_set.labels_file_id))
    surfaces = select(Label.label_id).where(
        Label.label_set_id == flag_set.label_set_id, Label.kind == "surface"
    )
    surface_ids = set(session.scalars(surfaces))

    # 0 は、壁や床など、物でない所
    covered: defaultdict[int, float] = defaultdict(float)
    for splat, amount in splats:
        if splat >= len(label_ids):
            continue
        at = splat * BYTES_PER_SPLAT
        number = int.from_bytes(object_numbers[at : at + BYTES_PER_SPLAT], "little")
        if number != 0 or label_ids[splat] in surface_ids:
            covered[number] += amount
    most = max(covered, key=lambda number: covered[number], default=0)
    return session.scalars(
        select(SceneObject).where(
            SceneObject.flag_set_id == flag_set.id, SceneObject.local_id == most
        )
    ).one_or_none()


def _find_number(object_numbers: bytes, number: int) -> Iterator[int]:
    """number が並んでいる所。粒は数百万あり、1 粒ずつ比べると 1 秒近くかかるので、まとめて探す。"""
    wanted = number.to_bytes(BYTES_PER_SPLAT, "little")
    at = object_numbers.find(wanted)
    while at != -1:
        splat, rest = divmod(at, BYTES_PER_SPLAT)
        # 隣り合う 2 粒にまたがって一致した所は、数えない
        if rest == 0:
            yield splat
        at = object_numbers.find(wanted, at + 1)
