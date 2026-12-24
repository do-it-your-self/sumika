"""物が、家の Splat のどの粒でできているか。"""

from collections.abc import Iterator

from sqlalchemy.orm import Session

from app.objects.models import SceneObject, SplatFlagSet
from app.scans.models import FileRef
from app.scans.stored_files import find_local_file

# 粒の印のファイルには、粒ごとに、物の番号が 2 バイト（リトルエンディアン）で並ぶ
BYTES_PER_SPLAT = 2


def find_splats_of(session: Session, chosen: SceneObject) -> list[int]:
    """物の粒の番号（Splat の中での並び順）を、小さい順に返す。"""
    flag_set = session.get_one(SplatFlagSet, chosen.flag_set_id)
    objects_file = find_local_file(session.get_one(FileRef, flag_set.objects_file_id))
    return list(_find_number(objects_file.read_bytes(), chosen.local_id))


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
