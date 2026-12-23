import pytest

from pipeline_setup.components import component as component_module
from pipeline_setup.components import container_image as container_image_module
from pipeline_setup.components.container_image import ContainerImage


@pytest.fixture
def container_image(monkeypatch, work_dir):
    definition_dir = work_dir / "sample-container"
    definition_dir.mkdir()
    (definition_dir / "Dockerfile").write_text("FROM one")
    monkeypatch.setattr(component_module, "DEPENDENCIES_DIR", work_dir)
    return ContainerImage(name="sample-container", purpose="", download_bytes=0, disk_bytes=0)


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
