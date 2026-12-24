"""答えるページ 1 つの中身。"""

from dataclasses import dataclass
from typing import Any

from pydantic import BaseModel


@dataclass(frozen=True)
class Page:
    material: BaseModel
    """判断の材料。工程が答えを使うときの材料と同じもの。"""
    shown: dict[str, Any]
    """画面に出す値。"""
    first_answer: dict[str, Any]
    """まだ答えていないときに、画面に出しておく答え。"""
