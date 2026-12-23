import pytest

from pipeline_setup.components import component as component_module
from pipeline_setup.components import python_environment as python_environment_module
from pipeline_setup.components.python_environment import PythonEnvironment


@pytest.fixture
def python_environment(monkeypatch, work_dir):
    definition_dir = work_dir / "dependencies" / "sample-env"
    definition_dir.mkdir(parents=True)
    (definition_dir / "uv.lock").write_text("version = 1")
    monkeypatch.setattr(component_module, "DEPENDENCIES_DIR", work_dir / "dependencies")
    return PythonEnvironment(name="sample-env", purpose="", download_bytes=0, disk_bytes=0)


def test_syncs_into_the_install_dir_with_a_temporary_cache(
    monkeypatch, work_dir, python_environment
):
    calls = []

    def run(command, *, directory, environment):
        calls.append((command, directory, environment))
        cache_dir = work_dir / "installed" / "sample-env-uv-cache"
        cache_dir.mkdir()

    monkeypatch.setenv("VIRTUAL_ENV", "the environment of the setup itself")
    monkeypatch.setattr(python_environment_module, "run", run)

    python_environment.install(work_dir / "installed")

    [(command, directory, environment)] = calls
    installed = work_dir / "installed"
    assert command == ["uv", "sync", "--locked"]
    assert directory == work_dir / "dependencies" / "sample-env"
    assert environment["UV_PROJECT_ENVIRONMENT"] == str(installed / "sample-env")
    assert environment["UV_CACHE_DIR"] == str(installed / "sample-env-uv-cache")
    assert "VIRTUAL_ENV" not in environment
    assert not (installed / "sample-env-uv-cache").exists()


def test_reuses_only_the_packages_that_uv_finished_unpacking(
    monkeypatch, work_dir, python_environment
):
    cache_dir = work_dir / "sample-env-uv-cache"
    for name in ("archive-v0/finished/package/file.py", ".tmp0123/package/file.py"):
        file = cache_dir / name
        file.parent.mkdir(parents=True)
        file.write_text("12345")
    given_to_uv = []

    def run(*args, **options):
        given_to_uv.extend(path.name for path in cache_dir.iterdir())

    monkeypatch.setattr(python_environment_module, "run", run)

    assert python_environment.reusable_bytes(work_dir / "sample-env") == 5
    python_environment.install(work_dir)

    assert given_to_uv == ["archive-v0"]


def test_installs_again_when_the_lock_file_changes(monkeypatch, work_dir, python_environment):
    monkeypatch.setattr(python_environment_module, "run", lambda *args, **options: None)
    python_environment.install(work_dir / "installed")
    assert python_environment.is_installed(work_dir / "installed")

    (python_environment.definition_dir / "uv.lock").write_text("version = 2")

    assert not python_environment.is_installed(work_dir / "installed")
