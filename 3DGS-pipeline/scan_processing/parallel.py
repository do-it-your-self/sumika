"""順番を保ったまま、同時に計算する。"""

import os
from collections import deque
from collections.abc import Callable, Iterable, Iterator
from concurrent.futures import ThreadPoolExecutor


def map_in_threads[T, R](function: Callable[[T], R], items: Iterable[T]) -> Iterator[R]:
    """項目を先に読み込みすぎてメモリーを使い切らないように、待たせる数を抑える。"""
    workers = os.cpu_count() or 1
    with ThreadPoolExecutor(workers) as pool:
        waiting = deque()
        for item in items:
            waiting.append(pool.submit(function, item))
            if len(waiting) > workers * 2:
                yield waiting.popleft().result()
        while waiting:
            yield waiting.popleft().result()
