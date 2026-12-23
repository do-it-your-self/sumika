import logging
import sys
import time

import pytest

from scan_processing.errors import ProcessingError
from scan_processing.programs import open_output, read_output


def python(code: str) -> list[str]:
    return [sys.executable, "-X", "utf8", "-c", code]


def test_returns_what_the_program_printed() -> None:
    assert read_output(python("print('写真')")).strip() == "写真"


def test_tells_the_last_lines_of_a_program_that_failed() -> None:
    code = "import sys; [print(f'行{n}', file=sys.stderr) for n in range(12)]; sys.exit(3)"
    with pytest.raises(ProcessingError) as error:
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


def test_reads_the_output_while_the_program_runs() -> None:
    code = "import sys; print('a', flush=True); sys.stdin.read(); print('b')"
    with open_output(python(code)) as output:
        assert output.readline().strip() == b"a"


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
