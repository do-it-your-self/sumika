"""そろえるものの定義を読む。"""

import tomllib

from pipeline_setup.components.archive import Archive
from pipeline_setup.components.component import Component
from pipeline_setup.components.container_image import ContainerImage
from pipeline_setup.components.model import Model
from pipeline_setup.components.node_project import NodeProject
from pipeline_setup.components.python_environment import PythonEnvironment
from pipeline_setup.errors import SetupError
from pipeline_setup.locations import DEPENDENCIES_DIR

KINDS: dict[str, type[Component]] = {
    "archive": Archive,
    "container-image": ContainerImage,
    "model": Model,
    "node-project": NodeProject,
    "python-environment": PythonEnvironment,
}


def load_components() -> list[Component]:
    definition = (DEPENDENCIES_DIR / "components.toml").read_text(encoding="utf-8")
    components = []
    for entry in tomllib.loads(definition)["component"]:
        kind = KINDS[entry.pop("kind")]
        components.append(kind(**entry))
    return components


def select_components(components: list[Component], names: list[str]) -> list[Component]:
    """名前で選ぶ。名前が無ければ全部を返す。順番は定義のまま変えない。"""
    if not names:
        return components
    unknown = set(names) - {component.name for component in components}
    if unknown:
        raise SetupError(f"定義に無い名前です: {', '.join(sorted(unknown))}")
    return [component for component in components if component.name in names]
