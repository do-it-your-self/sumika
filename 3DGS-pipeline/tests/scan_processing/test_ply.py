from pathlib import Path

import numpy as np
import pytest

from scan_processing.errors import ProcessingError
from scan_processing.splats.ply import count_splats, is_whole, read_splats
from tests.splat_files import write_splats


def test_reads_the_values_by_name_in_the_order_of_the_file(work_dir: Path) -> None:
    path = work_dir / "splat.ply"
    write_splats(path, [[1, 2, 3], [4, 5, 6]], opacity=[0.5, -0.5], f_rest_8=7)
    splats = read_splats(path)
    assert count_splats(path) == len(splats) == 2
    assert [splats[axis].tolist() for axis in "xyz"] == [[1, 4], [2, 5], [3, 6]]
    assert splats["opacity"].tolist() == [0.5, -0.5]
    assert splats["f_rest_8"].tolist() == [7, 7]


@pytest.mark.parametrize("kept", [0, 60, -1])
def test_notices_a_file_that_was_not_written_to_the_end(work_dir: Path, kept: int) -> None:
    path = work_dir / "splat.ply"
    write_splats(path, [[1, 2, 3], [4, 5, 6]])
    assert is_whole(path)
    path.write_bytes(path.read_bytes()[:kept])
    assert not is_whole(path)
    with pytest.raises(ProcessingError, match=r"splat\.ply が、途中で切れています"):
        read_splats(path)


def test_a_file_without_splats_is_whole(work_dir: Path) -> None:
    path = work_dir / "splat.ply"
    write_splats(path, np.empty((0, 3)))
    assert is_whole(path)
    assert len(read_splats(path)) == 0
