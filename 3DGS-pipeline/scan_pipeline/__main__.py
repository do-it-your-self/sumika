"""家の動画から内見用のスキャンを作るコマンド。

uv run python -m scan_pipeline status scan.toml   どこまで済んだかを見る
uv run python -m scan_pipeline run scan.toml      続きから流す
uv run python -m scan_pipeline run scan.toml --rerun-from frames_extract
                                                  その工程と、後ろの工程をやり直す
uv run python -m scan_pipeline accept scan.toml frames_extract
                                                  済んだあとで設定などが変わった工程の結果を、
                                                  作り直さずに使う
uv run python -m scan_pipeline answer scan.toml land_range
                                                  人が決めることを、ブラウザーのページで答える

設定のファイルの書き方は、settings.py にある。
"""

import argparse
import sys
from pathlib import Path

from pipeline_setup.locations import get_install_dir
from scan_pipeline.answer_pages.asking import PAGES, ask_person
from scan_pipeline.errors import InterruptedInQueue, PipelineError
from scan_pipeline.installed_tools import InstalledTools
from scan_pipeline.locations import get_work_dir
from scan_pipeline.settings import load_settings
from scan_pipeline.stages import STAGES
from scan_pipeline.status_report import print_status
from scan_pipeline.workflow.acceptance import accept_result
from scan_pipeline.workflow.child_processes import end_programs_with_this_process
from scan_pipeline.workflow.runner import run_stages
from scan_pipeline.workflow.stage_log import show_on_screen
from scan_processing.errors import ProcessingError


def main() -> int:
    arguments = _parse_arguments()
    try:
        settings = load_settings(arguments.settings, get_work_dir(), STAGES)
        if arguments.command == "status":
            print_status(STAGES, settings)
        elif arguments.command == "accept":
            changes = accept_result(STAGES, settings, arguments.stage)
            print(f"{arguments.stage} の結果を、作り直さずに使います。認めた変更:")
            print(*changes, sep="\n")
        elif arguments.command == "answer":
            print(ask_person(STAGES, settings, arguments.point, arguments.port))
        else:
            show_on_screen()
            end_programs_with_this_process()
            tools = InstalledTools(get_install_dir())
            run_stages(STAGES, settings, tools, arguments.rerun_from)
            print("すべての工程が済んでいます")
    except (PipelineError, ProcessingError) as error:
        print(f"止まりました: {error}", file=sys.stderr)
        return 1
    except InterruptedInQueue:
        print(
            "中断しました。まだ始めていないので、前の結果はそのままです。やり直すには、"
            "もう一度 --rerun-from を付けて流してください",
            file=sys.stderr,
        )
        return 130
    except KeyboardInterrupt:
        if arguments.command == "answer":
            print("答えを保存せずに終わりました", file=sys.stderr)
            return 130
        again = "もう一度流すと"
        if arguments.command == "run" and arguments.rerun_from is not None:
            again = "--rerun-from を付けずに、もう一度流すと"
        print(f"中断しました。{again}、続きから進みます", file=sys.stderr)
        return 130
    return 0


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m scan_pipeline",
        description="家の動画から、内見用のスキャンを作る",
    )
    commands = parser.add_subparsers(dest="command", required=True)
    status = commands.add_parser("status", help="どこまで済んだかを表示する")
    run = commands.add_parser("run", help="まだ済んでいない工程を、順に流す")
    accept = commands.add_parser(
        "accept", help="済んだあとで設定などが変わった工程の結果を、作り直さずに使う"
    )
    answer = commands.add_parser("answer", help="人が決めることを、ブラウザーのページで答える")
    for command in (status, run, accept, answer):
        command.add_argument("settings", type=Path, help="スキャンの設定のファイル（TOML）")
    a_stage = {"choices": [stage.name for stage in STAGES], "metavar": "工程"}
    run.add_argument(
        "--rerun-from", **a_stage, help="この工程と、後ろの工程を、済んでいてもやり直す"
    )
    accept.add_argument("stage", **a_stage, help="今の結果を使う工程")
    answer.add_argument("point", choices=[*PAGES], metavar="判断", help="答える判断の名前")
    answer.add_argument("--port", type=int, default=5200, help="ページを出すポート（標準は 5200）")
    return parser.parse_args()


if __name__ == "__main__":
    sys.exit(main())
