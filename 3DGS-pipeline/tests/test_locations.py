import pytest

from pipeline_setup.errors import SetupError
from pipeline_setup.locations import (
    DOCKER_DIR_VARIABLE,
    INSTALL_DIR_VARIABLE,
    PIPELINE_DIR,
    get_docker_dir,
    get_install_dir,
)


def test_uses_the_folder_in_the_repository_by_default(monkeypatch):
    monkeypatch.delenv(INSTALL_DIR_VARIABLE, raising=False)

    assert get_install_dir() == PIPELINE_DIR / "installed"


def test_uses_the_folder_in_the_environment_variable(monkeypatch, work_dir):
    monkeypatch.setenv(INSTALL_DIR_VARIABLE, str(work_dir))

    assert get_install_dir() == work_dir


def test_ignores_an_empty_environment_variable(monkeypatch):
    monkeypatch.setenv(INSTALL_DIR_VARIABLE, "")

    assert get_install_dir() == PIPELINE_DIR / "installed"


def test_the_docker_dir_must_be_specified(monkeypatch, work_dir):
    monkeypatch.setenv(DOCKER_DIR_VARIABLE, str(work_dir))
    assert get_docker_dir() == work_dir

    monkeypatch.delenv(DOCKER_DIR_VARIABLE)
    with pytest.raises(SetupError, match=DOCKER_DIR_VARIABLE):
        get_docker_dir()
