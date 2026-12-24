import os
import subprocess
import sys
import sysconfig
from pathlib import Path

import pytest

from scan_pipeline.locations import WORK_DIR_VARIABLE
from tests.scan_pipeline.samples import write_settings

PROGRAM = "import time; print('started', flush=True); time.sleep(5); print('left behind')"
RUN_A_PROGRAM = f"""
import site, subprocess, sys
site.addsitedir({sysconfig.get_path("purelib")!r})
from scan_pipeline import __main__ as command
command.run_stages = lambda *_: subprocess.run([sys.executable, "-c", {PROGRAM!r}])
sys.argv = ["scan_pipeline", "run", *sys.argv[1:]]
command.main()
"""


@pytest.mark.skipif(sys.platform != "win32", reason="Windows のときだけ、OS に頼む")
def test_a_program_does_not_stay_when_only_the_command_is_killed(work_dir: Path) -> None:
    # 仮想環境の python は、それだけでも子を一緒に終わらせるので、もとの python で動かす
    python = Path(sys.base_prefix, "python.exe")
    settings = write_settings(work_dir, '[judges]\nlabel_list = "rule"')
    arguments = [python, "-c", RUN_A_PROGRAM, settings]
    environment = {**os.environ, WORK_DIR_VARIABLE: str(work_dir)}
    with subprocess.Popen(arguments, stdout=subprocess.PIPE, env=environment) as command:
        assert command.stdout.readline().strip() == b"started"
        command.kill()
        # 出力は、ソフトも終わったときに閉じる。残っていれば、続きの文が届く
        assert command.stdout.read() == b""
