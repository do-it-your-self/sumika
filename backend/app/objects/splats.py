"""物が、家の Splat のどの粒でできているか。"""

from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.objects.models import SceneObject, SplatFlagSet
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
