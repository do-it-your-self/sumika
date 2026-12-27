"""バケットの直下にある資料などのファイルを、documents/ の下の、物件と資料の ID で分けた所へ移す。

2 回に分けて動かす。どちらも、途中で止まったら、もう一度動かせばよい。

copy：DB にあるファイルを 1 件ずつ、新しい場所へコピーし、大きさを確かめてから、
DB のパスを書き換える。
元のファイルは残すので、途中でも、画面からは前か後のどちらかの場所で読める。
delete-originals：新しい場所に同じ大きさのコピーがあるものだけを、直下から消す。
消したものは、30 日の間はバケットに残る。

使い方（backend で）:
uv run python scripts/move_documents.py copy --dry-run
"""

import argparse
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import Update, select, update  # noqa: E402
from sqlalchemy.orm import Session  # noqa: E402

from app.database import open_session  # noqa: E402
from app.memos.models import Memo  # noqa: E402
from app.properties.models import PropertyImage, PropertyScan  # noqa: E402
from app.property_documents.models import PropertyDocument, PropertyDocumentFile  # noqa: E402
from app.property_documents.thumbnails import thumbnail_path  # noqa: E402
from app.settings import settings  # noqa: E402
from app.uploads.document_paths import (  # noqa: E402
    document_file_path,
    memo_thumbnail_path,
    property_image_path,
)
from app.uploads.storage import get_s3_client  # noqa: E402
from scripts.bucket_files import describe_files, list_files  # noqa: E402

# 前に、資料、物件の画像、メモの画像を置いていた所
OLD_PREFIXES = ("properties/", "property-images/", "memos/")


def main() -> None:
    parser = argparse.ArgumentParser(description="資料などのファイルを documents/ に移す。")
    parser.add_argument("step", choices=["copy", "delete-originals"])
    parser.add_argument(
        "--dry-run", action="store_true", help="数と大きさを出すだけで、何も変えない"
    )
    arguments = parser.parse_args()
    if not settings.uploads_bucket:
        sys.exit("UPLOADS_BUCKET が設定されていません。")
    steps = {"copy": copy_documents, "delete-originals": delete_originals}
    with open_session() as session:
        print(f"DB：{session.get_bind().url.database}、バケット：{settings.uploads_bucket}")
        steps[arguments.step](session, get_s3_client(), settings.uploads_bucket, arguments.dry_run)


def copy_documents(session: Session, client: Any, bucket: str, dry_run: bool) -> None:
    files = list_files(client, bucket)
    moves = list(find_moves(session, bucket))
    missing = [old for old, _, _ in moves if old not in files]
    copies = {
        path: files[path]
        for old, _, _ in moves
        for path in (old, thumbnail_path(old))
        if path in files
    }
    print(f"DB のパスを書き換えるもの：{len(moves):,} 件")
    print(f"コピーするもの（小さい絵も含む）：{describe_files(copies)}")
    if missing:
        raise RuntimeError(f"バケットに無いファイルを指す行が {len(missing)} 件あります：{missing}")
    if dry_run:
        return

    for old, new, change_path in moves:
        copied = [new]
        copy_file(client, bucket, old, new)
        if thumbnail_path(old) in files:
            copied.append(thumbnail_path(new))
            copy_file(client, bucket, thumbnail_path(old), thumbnail_path(new))
        changed = session.execute(change_path).rowcount
        session.commit()
        if changed == 0:
            # コピーしている間に、画面から消された。コピーだけを残さない
            for path in copied:
                client.delete_object(Bucket=bucket, Key=path)
    print("コピーして、DB のパスを書き換えました")


def find_moves(session: Session, bucket: str) -> Iterator[tuple[str, str, Update]]:
    """直下のファイルを指す行の、今のパス、新しいパス、パスを書き換える文。"""
    root = f"s3://{bucket}"
    document_files = session.execute(
        select(PropertyDocumentFile, PropertyDocument.property_id)
        .join(PropertyDocument, PropertyDocumentFile.document_id == PropertyDocument.id)
        .where(PropertyDocumentFile.root == root)
        .order_by(PropertyDocumentFile.id)
    )
    for file, property_id in document_files:
        if file.path.startswith(OLD_PREFIXES):
            new = document_file_path(property_id, file.document_id, name_of(file.path))
            yield file.path, new, change(PropertyDocumentFile, "path", file.id, file.path, new)
    images = select(PropertyImage).where(PropertyImage.root == root).order_by(PropertyImage.id)
    for image in session.scalars(images):
        if image.path.startswith(OLD_PREFIXES):
            new = property_image_path(image.property_id, name_of(image.path))
            yield image.path, new, change(PropertyImage, "path", image.id, image.path, new)
    memos = session.execute(
        select(Memo, PropertyScan.property_id)
        .join(PropertyScan, Memo.property_scan_id == PropertyScan.id)
        .where(Memo.root == root)
        .order_by(Memo.id)
    )
    for memo, property_id in memos:
        old = memo.thumbnail_path
        if old.startswith(OLD_PREFIXES):
            new = memo_thumbnail_path(property_id, name_of(old))
            yield old, new, change(Memo, "thumbnail_path", memo.id, old, new)


def change(table: Any, column: str, row_id: int, old: str, new: str) -> Update:
    return (
        update(table)
        .where(table.id == row_id, getattr(table, column) == old)
        .values({column: new})
        .execution_options(synchronize_session=False)
    )


def copy_file(client: Any, bucket: str, old: str, new: str) -> None:
    client.copy_object(Bucket=bucket, Key=new, CopySource={"Bucket": bucket, "Key": old})
    sizes = [client.head_object(Bucket=bucket, Key=path)["ContentLength"] for path in (old, new)]
    if sizes[0] != sizes[1]:
        raise RuntimeError(f"{new} の大きさが、元のファイルと合いません")


def delete_originals(session: Session, client: Any, bucket: str, dry_run: bool) -> None:
    if any(find_moves(session, bucket)):
        raise RuntimeError("直下のファイルを指す行が DB にあります。先に copy を動かしてください")
    files = list_files(client, bucket)
    # 名前は、ほかと重ならないので、場所が変わっても、同じファイルだと分かる
    copies = {
        (name_of(path), size) for path, size in files.items() if path.startswith("documents/")
    }
    originals = {path: size for path, size in files.items() if path.startswith(OLD_PREFIXES)}
    copied = {path: size for path, size in originals.items() if (name_of(path), size) in copies}
    kept = {path: size for path, size in originals.items() if path not in copied}
    print(f"コピーがあるので、直下から消すもの：{describe_files(copied)}")
    print(f"コピーが無いので、残すもの：{describe_files(kept)}")
    if dry_run:
        return
    for path in copied:
        client.delete_object(Bucket=bucket, Key=path)
    print("消しました")


def name_of(path: str) -> str:
    return path.rsplit("/", 1)[-1]


if __name__ == "__main__":
    main()
