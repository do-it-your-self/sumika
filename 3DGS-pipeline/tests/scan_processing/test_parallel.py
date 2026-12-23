import itertools
import os
import time

import pytest

from scan_processing.parallel import map_in_threads


def test_keeps_the_order_of_the_items() -> None:
    def slow_first(number: int) -> int:
        time.sleep((20 - number) / 1000)
        return number * 10

    assert list(map_in_threads(slow_first, range(20))) == [number * 10 for number in range(20)]


def test_does_not_read_far_ahead_of_the_results() -> None:
    read = []

    def endless():
        for number in itertools.count():
            read.append(number)
            yield number

    results = map_in_threads(lambda number: number, endless())
    assert list(itertools.islice(results, 3)) == [0, 1, 2]
    assert len(read) <= 3 + os.cpu_count() * 2
    results.close()


def test_passes_on_the_error_of_an_item() -> None:
    with pytest.raises(ZeroDivisionError):
        list(map_in_threads(lambda number: 1 // number, [1, 0]))
