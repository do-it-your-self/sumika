import subprocess
import sys
import threading
import time
from pathlib import Path

import pytest

from scan_pipeline.errors import PipelineError
from scan_pipeline.workflow.run_lock import hold_folders, is_held

HOLD_UNTIL_KILLED = """
import sys, time
from pathlib import Path
from scan_pipeline.workflow.run_lock import hold_folders
with hold_folders([Path(sys.argv[1])]):
    print("held", flush=True)
    time.sleep(60)
"""


def test_a_folder_held_by_another_process_is_refused_until_it_ends(work_dir: Path) -> None:
    command = [sys.executable, "-c", HOLD_UNTIL_KILLED, str(work_dir)]
    with subprocess.Popen(command, stdout=subprocess.PIPE) as other:
        assert other.stdout.readline().strip() == b"held"
        assert is_held(work_dir)
        with pytest.raises(PipelineError), hold_folders([work_dir]):
            pass
        other.kill()
    # 異常に終わっても、OS が鍵を外す。止めてから外れるまでに、少しかかる
    deadline = time.monotonic() + 10
    while is_held(work_dir) and time.monotonic() < deadline:
        time.sleep(0.05)
    with hold_folders([work_dir]):
        assert is_held(work_dir)


def test_waits_for_a_command_that_only_looks_at_the_state(work_dir: Path) -> None:
    held = threading.Event()

    def look() -> None:
        with hold_folders([work_dir]):
            held.set()
            time.sleep(0.2)

    looking = threading.Thread(target=look)
    looking.start()
    held.wait()
    with hold_folders([work_dir]):
        pass
    looking.join()


def test_holds_every_folder_until_the_work_ends(work_dir: Path) -> None:
    folders = [work_dir / "photos", work_dir / "version"]
    with hold_folders(folders):
        assert [is_held(folder) for folder in folders] == [True, True]
    assert [is_held(folder) for folder in folders] == [False, False]


def test_lets_go_of_the_other_folders_when_one_is_in_use(work_dir: Path) -> None:
    free, used = work_dir / "free", work_dir / "used"
    with hold_folders([used]):
        with pytest.raises(PipelineError), hold_folders([free, used]):
            pass
        assert not is_held(free)


def test_looking_at_a_folder_does_not_create_it(work_dir: Path) -> None:
    assert not is_held(work_dir / "new")
    assert not (work_dir / "new").exists()
