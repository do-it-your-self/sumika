import sys

import pytest

from pipeline_setup import __main__ as main_module
from pipeline_setup.errors import SetupError


@pytest.mark.parametrize(
    ("error", "exit_code", "message"),
    [
        (SetupError("空きが足りません"), 1, "空きが足りません"),
        (KeyboardInterrupt(), 130, "中断しました"),
    ],
)
def test_ends_with_a_short_message(monkeypatch, capsys, error, exit_code, message):
    def fail(components, install_dir):
        raise error

    monkeypatch.setattr(sys, "argv", ["pipeline_setup", "install"])
    monkeypatch.setattr(main_module, "install_missing", fail)

    assert main_module.main() == exit_code

    assert message in capsys.readouterr().err
