import pytest

from pipeline_setup.disk_space import ensure_free_space
from pipeline_setup.errors import SetupError


def test_explains_which_folder_cannot_be_checked(work_dir):
    with pytest.raises(SetupError, match="missing の空きを調べられません"):
        ensure_free_space(work_dir / "missing", 0)
