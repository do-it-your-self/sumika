"""そろえるものの一覧を表示する。"""

from pathlib import Path

from pipeline_setup.components.component import Component
from pipeline_setup.errors import SetupError
from pipeline_setup.sizes import gigabytes


def print_status(components: list[Component], install_dir: Path) -> None:
    print(f"置き場所: {install_dir}")
    print()
    print("状態  名前                ダウンロード    ディスク  用途")
    missing = []
    for component in components:
        try:
            installed = component.is_installed(install_dir)
        except SetupError as error:
            print(f"不明  {component.name}: {error}")
            continue
        state = "済み"
        if not installed:
            state = "まだ"
            missing.append(component)
        print(
            f"{state}  {component.name:<18}"
            f"{gigabytes(component.download_bytes):>14}{gigabytes(component.disk_bytes):>12}"
            f"  {component.purpose}"
        )
    print()
    print(
        f"まだのものの合計: ダウンロード {gigabytes(sum(c.download_bytes for c in missing))}、"
        f"ディスク {gigabytes(sum(c.disk_bytes for c in missing))}"
    )
    for component in missing:
        if component.preparation:
            print(f"{component.name} の前にしておくこと: {component.preparation}")
