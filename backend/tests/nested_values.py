"""入れ子の値を作る。

浅い値で挟むので、最初の子や最後の子だけを調べるコードでは、深い値を見つけられない。
"""

from collections.abc import Callable
from typing import Any


def in_list(value: Any) -> list[Any]:
    return [0, value, 0]


def in_object(value: Any) -> dict[str, Any]:
    return {"a": 0, "b": value, "c": 0}


def nest(wrap: Callable[[Any], Any], depth: int) -> Any:
    value = None
    for _ in range(depth):
        value = wrap(value)
    return value
