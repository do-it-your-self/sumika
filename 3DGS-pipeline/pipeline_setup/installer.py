"""足りないものを順に入れる。"""

from pathlib import Path

from pipeline_setup.components.component import Component
from pipeline_setup.sizes import gigabytes


def install_missing(components: list[Component], install_dir: Path) -> None:
    """失敗したら、そこで止まる。もう一度動かすと、入ったものを飛ばして続きから入れる。"""
    for component in components:
        if component.is_installed(install_dir):
            _report(f"{component.name}: もう入っています")
            continue
        _report(
            f"{component.name}: 入れます（ダウンロード {gigabytes(component.download_bytes)}、"
            f"ディスク {gigabytes(component.disk_bytes)}）"
        )
        if component.preparation:
            _report(f"  先にしておくこと: {component.preparation}")
        component.install(install_dir)
        _report(f"{component.name}: 入りました")


def _report(message: str) -> None:
    # 外部のコマンドの出力と順番が入れ替わらないように、すぐに書き出す
    print(message, flush=True)
