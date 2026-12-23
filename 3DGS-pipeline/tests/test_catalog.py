import re

import pytest

from pipeline_setup.catalog import load_components, select_components
from pipeline_setup.components.archive import Archive
from pipeline_setup.components.container_image import ContainerImage
from pipeline_setup.components.model import Model
from pipeline_setup.components.node_project import NodeProject
from pipeline_setup.components.python_environment import PythonEnvironment
from pipeline_setup.errors import SetupError
from pipeline_setup.locations import PIPELINE_DIR
from pipeline_setup.sizes import gigabytes

COMPONENTS = load_components()


def names_of(components) -> list[str]:
    return [component.name for component in components]


def test_names_are_unique():
    assert len(set(names_of(COMPONENTS))) == len(COMPONENTS)


@pytest.mark.parametrize("component", COMPONENTS, ids=names_of(COMPONENTS))
def test_every_component_tells_its_purpose_and_size(component):
    assert component.purpose
    assert component.download_bytes > 0
    assert component.disk_bytes > 0


@pytest.mark.parametrize("component", COMPONENTS, ids=names_of(COMPONENTS))
def test_the_content_of_every_component_is_fixed(component):
    match component:
        case Archive():
            for distribution in component.distributions.values():
                assert re.fullmatch(r"[0-9a-f]{64}", distribution["sha256"])
        case Model():
            assert re.fullmatch(r"[0-9a-f]{40}", component.revision)
        case NodeProject():
            assert (component.definition_dir / "package-lock.json").is_file()
        case PythonEnvironment():
            assert (component.definition_dir / "uv.lock").is_file()
        case ContainerImage():
            dockerfile = (component.definition_dir / "Dockerfile").read_text(encoding="utf-8")
            assert re.search(r"^FROM \S+@sha256:[0-9a-f]{64}$", dockerfile, re.MULTILINE)


def test_the_readme_tells_the_same_sizes_as_the_definition():
    readme = (PIPELINE_DIR / "README.md").read_text(encoding="utf-8")
    rows = re.findall(r"^\| `(.+)` \| .+ \| (.+ GB) \| (.+ GB) \|$", readme, re.MULTILINE)
    total = re.search(r"^\| 合計 \| \| (.+ GB) \| (.+ GB) \|$", readme, re.MULTILINE)

    assert rows == [
        (component.name, gigabytes(component.download_bytes), gigabytes(component.disk_bytes))
        for component in COMPONENTS
    ]
    assert total.groups() == (
        gigabytes(sum(component.download_bytes for component in COMPONENTS)),
        gigabytes(sum(component.disk_bytes for component in COMPONENTS)),
    )


def test_selects_by_name_in_the_defined_order():
    assert names_of(select_components(COMPONENTS, ["brush", "ffmpeg"])) == ["ffmpeg", "brush"]


def test_selects_all_without_names():
    assert select_components(COMPONENTS, []) == COMPONENTS


def test_rejects_an_unknown_name():
    with pytest.raises(SetupError, match="unknown"):
        select_components(COMPONENTS, ["ffmpeg", "unknown"])
