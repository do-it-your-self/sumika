"""スキャンのファイルのうち、内見に要るものだけを、資料と同じ S3 のバケットの scans/ に置く。

置くのは、Splat、粒ごとのラベル、写真、成果物の一覧（manifest.json）と値のファイル。
もう同じ大きさで置いてあるものは飛ばすので、途中で止まっても、もう一度動かせば続きから置く。

使い方（backend で）:
uv run python scripts/upload_scan.py --dry-run <manifest.json の場所>
"""

import argparse
import mimetypes
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from typing import Any

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from app.scan_loading.__main__ import DATA_DIR  # noqa: E402
from app.scan_loading.artifacts import Manifest  # noqa: E402
from app.scan_loading.colmap import read_images  # noqa: E402
from app.settings import settings  # noqa: E402
from app.uploads.storage import get_s3_client  # noqa: E402
from scripts.bucket_files import describe_files, list_files  # noqa: E402

FILES_AT_ONCE = 8
FILES_PER_REPORT = 500


def main() -> None:
    parser = argparse.ArgumentParser(description="スキャンを S3 のバケットに置く。")
    parser.add_argument("manifest", type=Path, help="成果物の一覧（manifest.json）")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DATA_DIR,
        help="data/ の場所。省くと、リポジトリの直下の data/",
    )
    parser.add_argument(
        "--dry-run", action="store_true", help="数と大きさを出すだけで、何も置かない"
    )
    arguments = parser.parse_args()
    if not settings.uploads_bucket:
        sys.exit("UPLOADS_BUCKET が設定されていません。")
    upload_scan(
        get_s3_client(),
        settings.uploads_bucket,
        arguments.manifest.resolve(),
        arguments.data_dir.resolve(),
        arguments.dry_run,
    )


def upload_scan(
    client: Any, bucket: str, manifest_path: Path, data_dir: Path, dry_run: bool
) -> None:
    sizes = {path: (data_dir / path).stat().st_size for path in find_files(manifest_path, data_dir)}
    placed = list_files(client, bucket, "scans/")
    missing = {path: size for path, size in sizes.items() if placed.get(path) != size}
    print(f"置くもの：{describe_files(sizes)}")
    print(f"このうち、まだ無いもの：{describe_files(missing)}")
    if dry_run:
        return

    def upload(path: str) -> None:
        content_type = mimetypes.guess_type(path)[0] or "application/octet-stream"
        client.upload_file(
            str(data_dir / path), bucket, path, ExtraArgs={"ContentType": content_type}
        )

    with ThreadPoolExecutor(FILES_AT_ONCE) as pool:
        uploads = [pool.submit(upload, path) for path in missing]
        try:
            for done, finished in enumerate(uploads, 1):
                finished.result()
                if done % FILES_PER_REPORT == 0:
                    print(f"{done} / {len(uploads)} 件")
        except BaseException:
            # 残りを何千件も試し続けずに、すぐに止まる
            pool.shutdown(cancel_futures=True)
            raise

    placed = list_files(client, bucket, "scans/")
    wrong = [path for path, size in sizes.items() if placed.get(path) != size]
    if wrong:
        raise RuntimeError(f"{len(wrong)} 件の大きさが、元のファイルと合いません：{wrong[0]} など")
    print("すべて、同じ大きさで置いてあります")


def find_files(manifest_path: Path, data_dir: Path) -> list[str]:
    """置くファイルの、data/ の下のパス。DB に入るパスと同じもの。"""
    manifest = Manifest.model_validate_json(manifest_path.read_bytes())
    files = manifest.files
    labels = files.splat_labels.path
    # 使わなかった写真がフォルダーに残っていても置かないように、位置の分かった写真だけを選ぶ
    photos = read_images(data_dir / files.colmap_model.path / "images.bin")
    scene = manifest_path.parent.relative_to(data_dir).as_posix()
    return [
        files.web_splat.path,
        f"{labels}.bin",
        f"{labels}-objects.bin",
        f"{labels}.json",
        *(f"{files.photos_dir.path}/{photo.name}" for photo in photos),
        *(f"{scene}/{name}" for name in (manifest_path.name, *manifest.parts)),
    ]


if __name__ == "__main__":
    main()
