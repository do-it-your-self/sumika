"""パスに書かれたキーからスキャンを探す。"""

from typing import Annotated

from fastapi import Depends, HTTPException
from sqlalchemy import select

from app.database import DatabaseSession
from app.scans.models import Scan


def find_scan(key: str, session: DatabaseSession) -> Scan:
    scan = session.scalars(select(Scan).where(Scan.key == key)).one_or_none()
    if scan is None:
        raise HTTPException(404, f"{key} というスキャンはありません")
    return scan


# パスの {key} が指すスキャン。無ければ 404 を返す
RequestedScan = Annotated[Scan, Depends(find_scan)]
