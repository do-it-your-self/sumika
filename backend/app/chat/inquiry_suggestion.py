"""答えを確かめて、担当者への問い合わせを勧めるかを決める。"""

from collections.abc import Iterable

from app.chat.schemas import Basis, DocumentBasis, FactBasis, RoomBasis


def suggests_inquiry(bases: Iterable[Basis]) -> bool:
    """答え全体の根拠を受け取り、チェックリストに 1 つでも当てはまれば勧める。

    項目を足すときは、or でつなぐ。
    """
    return _lacks_house_basis(bases)


def _lacks_house_basis(bases: Iterable[Basis]) -> bool:
    """資料も、スキャンの値も、部屋も根拠にしていない。一般の知識や画面の絵だけの答えも入る。"""
    return not any(isinstance(basis, (DocumentBasis, FactBasis, RoomBasis)) for basis in bases)
