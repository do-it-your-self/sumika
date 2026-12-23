import hashlib
import platform
import zipfile

import pytest

from pipeline_setup.components.archive import Archive
from pipeline_setup.errors import SetupError


@pytest.fixture
def source(work_dir):
    """配布されている zip の代わり。"""
    path = work_dir / "tool-windows.zip"
    with zipfile.ZipFile(path, "w") as archive:
        archive.writestr("bin/tool.exe", "tool")
    return path


def make_archive(distributions: dict[str, dict[str, str]]) -> Archive:
    return Archive(
        name="tool",
        purpose="",
        version="1.0",
        download_bytes=0,
        disk_bytes=0,
        distributions=distributions,
    )


def for_this_system(source, sha256: str) -> dict[str, dict[str, str]]:
    return {platform.system().lower(): {"url": source.as_uri(), "sha256": sha256}}


def test_unpacks_into_a_folder_with_the_version(work_dir, source):
    sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    archive = make_archive(for_this_system(source, sha256))

    archive.install(work_dir / "installed")

    folder = work_dir / "installed" / "tool-1.0"
    assert (folder / "bin" / "tool.exe").read_text() == "tool"
    assert not (folder / "tool-windows.zip").exists()
    assert archive.is_installed(work_dir / "installed")


def test_does_not_keep_the_files_of_the_previous_distribution(work_dir, source):
    sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    make_archive(for_this_system(source, sha256)).install(work_dir / "installed")
    with zipfile.ZipFile(source, "w") as archive:
        archive.writestr("bin/new-tool.exe", "new tool")

    sha256 = hashlib.sha256(source.read_bytes()).hexdigest()
    make_archive(for_this_system(source, sha256)).install(work_dir / "installed")

    names = [path.name for path in (work_dir / "installed" / "tool-1.0" / "bin").iterdir()]
    assert names == ["new-tool.exe"]


def test_rejects_a_file_with_an_unexpected_content(work_dir, source):
    archive = make_archive(for_this_system(source, "0" * 64))

    with pytest.raises(SetupError, match="SHA-256"):
        archive.install(work_dir / "installed")

    assert list((work_dir / "installed" / "tool-1.0").iterdir()) == []


def test_explains_when_the_file_cannot_be_downloaded(work_dir, source):
    source.unlink()
    archive = make_archive(for_this_system(source, "0" * 64))

    with pytest.raises(SetupError, match="取れませんでした"):
        archive.install(work_dir / "installed")


def test_explains_when_there_is_no_distribution_for_the_system(work_dir):
    archive = make_archive({})

    with pytest.raises(SetupError, match="components.toml"):
        archive.is_installed(work_dir)
