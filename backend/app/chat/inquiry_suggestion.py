"""担当者への問い合わせを勧めるかを決める。"""

from collections.abc import Collection

from app.chat.schemas import Basis, GeneralKnowledgeBasis, ScreenBasis


def suggests_inquiry(bases: Collection[Basis], *, is_left_to_staff: bool) -> bool:
    """AI が担当者に任せたか、答え全体の根拠が、一般の知識か画面の絵だけのときに勧める。

    根拠が 1 つも無い答えには、お礼への返事や、防犯の弱さを聞かれて断った答えがあるので、勧めない。
    """
    return is_left_to_staff or _uses_only_general_knowledge(bases)


def _uses_only_general_knowledge(bases: Collection[Basis]) -> bool:
    return bool(bases) and all(
        isinstance(basis, (GeneralKnowledgeBasis, ScreenBasis)) for basis in bases
    )
