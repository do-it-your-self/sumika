from dataclasses import replace

import pytest

from pipeline_setup.components import component as component_module
from pipeline_setup.components import container_image as container_image_module
from pipeline_setup.components.container_image import ContainerImage
from pipeline_setup.errors import SetupError
from pipeline_setup.locations import DOCKER_DIR_VARIABLE


@pytest.fixture
def container_image(monkeypatch, work_dir):
    definition_dir = work_dir / "sample-container"
    definition_dir.mkdir()
    (definition_dir / "Dockerfile").write_text("FROM one")
    monkeypatch.setattr(component_module, "DEPENDENCIES_DIR", work_dir)
    return ContainerImage(name="sample-container", purpose="", download_bytes=0, disk_bytes=0)


@pytest.fixture
def commands(monkeypatch) -> list[list[str]]:
    """動かすはずだったコマンド。"""
    recorded = []
    monkeypatch.setattr(container_image_module, "run", recorded.append)
    return recorded


def test_the_image_name_changes_with_the_dockerfile(container_image):
    before = container_image.image_name()

    (container_image.definition_dir / "Dockerfile").write_text("FROM two")

    assert container_image.image_name() != before


@pytest.mark.parametrize(("output", "installed"), [("sha256:0123\n", True), ("", False)])
def test_asks_docker_whether_the_image_exists(
    monkeypatch, work_dir, container_image, output, installed
):
    monkeypatch.setattr(container_image_module, "read_output", lambda command: output)

    assert container_image.is_installed(work_dir) is installed


def test_builds_the_image(monkeypatch, work_dir, container_image, commands):
    monkeypatch.setenv(DOCKER_DIR_VARIABLE, str(work_dir))

    container_image.install(work_dir)

    [command] = commands
    assert command[:2] == ["docker", "build"]
    assert container_image.image_name() in command


def test_does_not_build_without_the_docker_dir(monkeypatch, work_dir, container_image, commands):
    monkeypatch.delenv(DOCKER_DIR_VARIABLE, raising=False)

    with pytest.raises(SetupError, match=DOCKER_DIR_VARIABLE):
        container_image.install(work_dir)

    assert commands == []


def test_does_not_build_when_the_disk_is_too_small(
    monkeypatch, work_dir, container_image, commands
):
    monkeypatch.setenv(DOCKER_DIR_VARIABLE, str(work_dir))

    with pytest.raises(SetupError, match="空きが足りません"):
        replace(container_image, disk_bytes=10**18).install(work_dir)

    assert commands == []
