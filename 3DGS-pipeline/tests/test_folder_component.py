import shutil
from dataclasses import dataclass, replace
from pathlib import Path

import pytest

from pipeline_setup.components.folder_component import FolderComponent
from pipeline_setup.disk_space import WORKING_BYTES
from pipeline_setup.errors import SetupError


@dataclass(frozen=True, kw_only=True)
class Note(FolderComponent):
    """ファイルを 1 つ書くだけのもの。"""

    text: str
    reusable: int = 0

    def reusable_bytes(self, folder: Path) -> int:
        return self.reusable

    def definition_id(self) -> str:
        return self.text

    def fill(self, folder: Path) -> None:
        (folder / "note.txt").write_text(self.text, encoding="utf-8")


class InterruptedNote(Note):
    def fill(self, folder: Path) -> None:
        super().fill(folder)
        raise SetupError("途中で止まった")


def make_note(kind: type[Note] = Note, text: str = "1", disk_bytes: int = 0) -> Note:
    return kind(name="note", purpose="", download_bytes=0, disk_bytes=disk_bytes, text=text)


def test_is_installed_after_install(work_dir):
    note = make_note()
    assert not note.is_installed(work_dir)

    note.install(work_dir)

    assert note.is_installed(work_dir)


def test_is_not_installed_when_interrupted(work_dir):
    note = make_note(InterruptedNote)

    with pytest.raises(SetupError):
        note.install(work_dir)

    assert (work_dir / "note" / "note.txt").exists()
    assert not note.is_installed(work_dir)


def test_is_not_installed_when_the_definition_returns_after_an_interrupted_update(work_dir):
    make_note(text="1").install(work_dir)
    with pytest.raises(SetupError):
        make_note(InterruptedNote, text="2").install(work_dir)

    assert not make_note(text="1").is_installed(work_dir)


def test_is_not_installed_when_the_definition_changes(work_dir):
    make_note(text="1").install(work_dir)

    assert not make_note(text="2").is_installed(work_dir)


def test_stops_before_filling_when_the_disk_is_too_small(work_dir):
    note = make_note(disk_bytes=10**18)

    with pytest.raises(SetupError, match="空きが足りません"):
        note.install(work_dir)

    assert not (work_dir / "note" / "note.txt").exists()


def test_does_not_ask_space_for_what_is_already_downloaded(work_dir):
    free = shutil.disk_usage(work_dir).free
    note = make_note(disk_bytes=free)
    with pytest.raises(SetupError, match="空きが足りません"):
        note.install(work_dir)

    replace(note, reusable=2 * WORKING_BYTES).install(work_dir)

    assert note.is_installed(work_dir)
