"""そろえるものの一覧を表示する。"""

from pathlib import Path

from pipeline_setup.components.component import Component
from pipeline_setup.errors import SetupError
from pipeline_setup.sizes import gigabytes


def print_status(components: list[Component], install_dir: Path) -> None:
    print(f"置き場所: {install_dir}")
    print()
    print("状態  名前                ダウンロード    ディスク  用途")
    remaining = []
    problems = []
    for component in components:
        state = "済み"
        try:
            if not component.is_installed(install_dir):
                state = "まだ"
        except SetupError as error:
            state = "不明"
            problems.append(f"{component.name} が入っているかを調べられません: {error}")
        if state != "済み":
            remaining.append(component)
        print(
            f"{state}  {component.name:<18}"
            f"{gigabytes(component.download_bytes):>14}{gigabytes(component.disk_bytes):>12}"
            f"  {component.purpose}"
        )
    print()
    for problem in problems:
        print(problem)
    download_bytes = sum(component.download_bytes for component in remaining)
    disk_bytes = sum(component.disk_bytes for component in remaining)
    print(
        f"「まだ」と「不明」の合計: ダウンロード {gigabytes(download_bytes)}、"
        f"ディスク {gigabytes(disk_bytes)}"
    )
    for component in remaining:
        if component.preparation:
            print(f"{component.name} の前にしておくこと: {component.preparation}")
