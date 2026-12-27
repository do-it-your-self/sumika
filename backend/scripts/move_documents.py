"""バケットの直下にある資料などのファイルを、documents/ の下へ移す。

2 回に分けて動かす。copy は documents/ へコピーするだけで、元のファイルは残す。
delete-originals は、すべてのコピーがそろっているときだけ、元のファイルを消す。
どちらも、途中で止まったら、もう一度動かせばよい。消したものは、30 日の間はバケットに残る。

使い方（backend で）:
uv run python scripts/move_documents.py copy --dry-run
"""

import argparse
import sys
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.settings import settings  # noqa: E402
from app.uploads.storage import DOCUMENTS_PREFIX, get_s3_client  # noqa: E402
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
    steps[arguments.step](get_s3_client(), settings.uploads_bucket, arguments.dry_run)


def copy_documents(client: Any, bucket: str, dry_run: bool) -> None:
    originals, missing = compare(client, bucket)
    print(f"直下にあるもの：{describe_files(originals)}")
    print(f"このうち、まだコピーが無いもの：{describe_files(missing)}")
    if dry_run:
        return
    for path in missing:
        client.copy_object(
            Bucket=bucket,
            Key=DOCUMENTS_PREFIX + path,
            CopySource={"Bucket": bucket, "Key": path},
        )
    _, missing = compare(client, bucket)
    if missing:
        raise RuntimeError(f"コピーの大きさが合わないものがあります：{describe_files(missing)}")
    print("すべて、同じ大きさのコピーがあります")


def delete_originals(client: Any, bucket: str, dry_run: bool) -> None:
    originals, missing = compare(client, bucket)
    if missing:
        raise RuntimeError(
            f"まだコピーが無いものがあるので、消しません。先に copy を動かしてください："
            f"{describe_files(missing)}"
        )
    print(f"コピーがあるので、直下から消すもの：{describe_files(originals)}")
    if dry_run:
        return
    for path in originals:
        client.delete_object(Bucket=bucket, Key=path)
    print("消しました")


def compare(client: Any, bucket: str) -> tuple[dict[str, int], dict[str, int]]:
    """直下にあるファイルと、そのうち、同じ大きさのコピーが documents/ に無いもの。"""
    files = list_files(client, bucket)
    originals = {path: size for path, size in files.items() if path.startswith(OLD_PREFIXES)}
    missing = {
        path: size for path, size in originals.items() if files.get(DOCUMENTS_PREFIX + path) != size
    }
    return originals, missing


if __name__ == "__main__":
    main()
