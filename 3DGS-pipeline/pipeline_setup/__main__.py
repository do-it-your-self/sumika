"""セットアップのコマンド。

uv run python -m pipeline_setup status                そろえるものの一覧と大きさを見る
uv run python -m pipeline_setup install               足りないものを順に入れる
uv run python -m pipeline_setup install colmap brush  選んだものだけを入れる
"""

import argparse
import sys

from pipeline_setup.catalog import load_components, select_components
from pipeline_setup.errors import SetupError
from pipeline_setup.installer import install_missing
from pipeline_setup.locations import get_install_dir
from pipeline_setup.status_report import print_status


def main() -> int:
    arguments = _parse_arguments()
    components = load_components()
    try:
        if arguments.command == "status":
            print_status(components, get_install_dir())
        else:
            install_missing(select_components(components, arguments.names), get_install_dir())
    except SetupError as error:
        print(f"止まりました: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("中断しました。もう一度動かすと、続きから入れます", file=sys.stderr)
        return 130
    return 0


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m pipeline_setup",
        description="パイプラインに要る外部のソフト、モデル、Python の環境をそろえる",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("status", help="そろえるものの一覧と大きさを表示する")
    install = commands.add_parser("install", help="足りないものを順に入れる")
    install.add_argument("names", nargs="*", help="入れるものの名前。省くと全部")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
