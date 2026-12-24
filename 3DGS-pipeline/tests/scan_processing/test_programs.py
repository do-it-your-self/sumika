import logging
import signal
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import pytest

from scan_processing import programs
from scan_processing.errors import ProcessingError, ProgramFailed
from scan_processing.programs import open_output, read_output, run_program


def python(code: str) -> list[str]:
    return [sys.executable, "-X", "utf8", "-c", code]


def test_returns_what_the_program_printed() -> None:
    assert read_output(python("print('写真')")).strip() == "写真"


def test_tells_the_last_lines_of_a_program_that_failed() -> None:
    code = "import sys; [print(f'行{n}', file=sys.stderr) for n in range(12)]; sys.exit(3)"
    with pytest.raises(ProgramFailed) as error:
        read_output(python(code))
    message = str(error.value)
    assert "終了コード 3" in message
    assert message.splitlines()[1:] == [f"行{number}" for number in range(2, 12)]


def test_a_message_in_another_encoding_does_not_hide_the_failure() -> None:
    code = "import sys; sys.stderr.buffer.write('失敗'.encode('cp932')); sys.exit(1)"
    with pytest.raises(ProcessingError, match="終了コード 1"):
        read_output(python(code))


def test_logs_the_command_and_the_messages(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    read_output(python("import sys; print('注意', file=sys.stderr)"))
    assert "import sys" in caplog.messages[0]
    assert caplog.messages[1] == "注意"


def test_runs_in_the_folder_with_the_variables_added(work_dir: Path) -> None:
    code = (
        "import os; open('seen.txt', 'w').write(f\"{os.environ['COLOR']} {'PATH' in os.environ}\")"
    )
    run_program(python(code), cwd=work_dir, variables={"COLOR": "red"})
    assert (work_dir / "seen.txt").read_text() == "red True"


def test_reads_the_output_of_a_program_in_the_folder(work_dir: Path) -> None:
    with open_output(python("import os; print(os.getcwd())"), cwd=work_dir) as output:
        assert Path(output.read().decode().strip()) == work_dir


@pytest.mark.parametrize(
    "use", ["run_program(command)", "read_output(command)", "with open_output(command): pass"]
)
def test_a_program_does_not_get_what_is_typed_in_the_terminal(use: str) -> None:
    code = (
        "import sys\n"
        "from scan_processing.programs import open_output, read_output, run_program\n"
        "command = [sys.executable, '-c', 'import sys; sys.exit(len(sys.stdin.read()))']\n"
    )
    subprocess.run(python(code + use), input=b"q", check=True)


def test_reads_the_output_while_the_program_runs() -> None:
    code = (
        "import pathlib, sys, time\n"
        "print('a', flush=True)\n"
        "while not pathlib.Path(sys.argv[1]).exists(): time.sleep(0.01)\n"
        "print('b')"
    )
    with tempfile.TemporaryDirectory() as folder:
        seen = Path(folder) / "seen"
        with open_output([*python(code), seen]) as output:
            assert output.readline().strip() == b"a"
            seen.touch()
            assert output.read().strip() == b"b"


def test_a_program_that_writes_many_messages_does_not_get_stuck() -> None:
    code = "import sys; sys.stderr.write('x' * 1_000_000); print('end')"
    with open_output(python(code)) as output:
        assert output.read().strip() == b"end"


def test_fails_when_a_program_that_was_read_to_the_end_failed() -> None:
    code = "import sys; print('a'); print('だめ', file=sys.stderr); sys.exit(1)"
    with (
        pytest.raises(ProcessingError, match="だめ"),
        open_output(python(code)) as output,
    ):
        output.read()


def test_stops_the_program_when_the_reader_fails() -> None:
    started = time.perf_counter()
    code = "import time; print('a', flush=True); time.sleep(30)"
    with pytest.raises(KeyError), open_output(python(code)) as output:
        output.readline()
        raise KeyError
    assert time.perf_counter() - started < 10


def test_logs_every_line_of_a_long_program(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.DEBUG)
    run_program(python("import sys; print('途中', flush=True); print('注意', file=sys.stderr)"))
    assert "import sys" in caplog.messages[0]
    assert caplog.messages[1:] == ["途中", "注意"]


def test_tells_the_last_lines_of_a_long_program_that_failed() -> None:
    code = "import sys; [print(f'行{n}', flush=True) for n in range(12)]; sys.exit('だめ')"
    with pytest.raises(ProcessingError) as error:
        run_program(python(code))
    message = str(error.value)
    assert "終了コード 1" in message
    assert message.splitlines()[1:] == [*(f"行{number}" for number in range(3, 12)), "だめ"]


def test_a_long_program_does_not_go_on_after_an_interruption(
    work_dir: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """次の行をなかなか書かないソフトでも、Ctrl+C を 1 回押せば止まる。"""

    def press_ctrl_c(_message: str, line: str) -> None:
        if line == "始め":
            signal.raise_signal(signal.SIGINT)

    monkeypatch.setattr(programs.logger, "debug", press_ctrl_c)
    signal_file, later = work_dir / "signal", work_dir / "later"
    code = (
        "import pathlib, sys, time\n"
        "print('始め', flush=True)\n"
        "end = time.time() + 20\n"
        "while not pathlib.Path(sys.argv[1]).exists() and time.time() < end: time.sleep(0.01)\n"
        "pathlib.Path(sys.argv[2]).touch()"
    )
    with pytest.raises(KeyboardInterrupt):
        run_program([*python(code), signal_file, later])
    signal_file.touch()
    time.sleep(0.5)
    assert not later.exists()


def test_a_long_program_does_not_go_on_when_its_output_cannot_be_read(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def fail(_message: str, line: str) -> None:
        if line == "始め":
            raise KeyError

    monkeypatch.setattr(programs.logger, "debug", fail)
    started = time.perf_counter()
    with pytest.raises(KeyError):
        run_program(python("import time; print('始め', flush=True); time.sleep(30)"))
    assert time.perf_counter() - started < 10
