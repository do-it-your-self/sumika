"""スキャンで最初に撮った写真を探す。"""

from sqlalchemy import ColumnElement, ScalarSelect, func, select

from app.photos.models import Photo


def first_photo_id_of(scan_id: int | ColumnElement[int]) -> ScalarSelect[int | None]:
    """スキャンで最初に撮った写真の ID。直した画面は、撮った写真ではないので除く。"""
    return (
        select(func.min(Photo.id))
        .where(Photo.scan_id == scan_id, Photo.kind == "real")
        .scalar_subquery()
    )
