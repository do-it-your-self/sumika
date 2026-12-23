"""足りないものを順に入れる。"""

from pathlib import Path

from pipeline_setup.components.component import Component
from pipeline_setup.errors import SetupError
from pipeline_setup.sizes import gigabytes


def install_missing(components: list[Component], install_dir: Path) -> None:
    """入らないものがあっても、残りを入れてから、理由をまとめて知らせる。

    もう一度動かすと、入ったものを飛ばして、残りだけを入れる。
    """
    try:
        install_dir.mkdir(parents=True, exist_ok=True)
    except OSError as error:
        raise SetupError(f"置き場所 {install_dir} を作れません: {error}") from error
    failures = []
    for component in components:
        try:
            _install_if_missing(component, install_dir)
        except (SetupError, OSError) as error:
            _report(f"{component.name}: 入りませんでした: {error}")
            failures.append(f"  {component.name}: {error}")
    if failures:
        raise SetupError(
            "\n".join(
                ["入らなかったものがあります。原因を直して、もう一度動かしてください", *failures]
            )
        )


def _install_if_missing(component: Component, install_dir: Path) -> None:
    if component.is_installed(install_dir):
        _report(f"{component.name}: もう入っています")
        return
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
