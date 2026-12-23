"""スキャンを DB に読み込むコマンド。

backend/ で、成果物の一覧を渡して動かす。

    uv run python -m app.scan_loading ../data/scans/<家>/<撮影日>/<バージョン>/scene/manifest.json
"""

import argparse
import sys
from pathlib import Path

from sqlalchemy.orm import Session

from app.database import engine
from app.kinds.sync import sync_kinds
from app.scan_loading.load import ScanAlreadyLoaded, load_scan

DATA_DIR = Path(__file__).resolve().parents[3] / "data"


def main() -> None:
    arguments = _parse_arguments()
    try:
        with Session(engine) as session, session.begin():
            # API を起動する前でも、関係や値の種類が DB にあるようにする
            sync_kinds(session)
            key = load_scan(session, arguments.manifest, arguments.data_dir.resolve()).key
    except ScanAlreadyLoaded as error:
        sys.exit(str(error))
    print(f"{key} を読み込みました")


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.scan_loading",
        description="data/ に置いたスキャンの成果物を、DB に読み込む。",
    )
    parser.add_argument("manifest", type=Path, help="成果物の一覧（manifest.json）")
    parser.add_argument(
        "--data-dir",
        type=Path,
        default=DATA_DIR,
        help="data/ の場所。省くと、リポジトリの直下の data/",
    )
    return parser.parse_args()


if __name__ == "__main__":
    main()
