"""判断 1 か所の形。"""

from collections.abc import Callable
from dataclasses import dataclass
from enum import StrEnum
from pathlib import Path

from pydantic import BaseModel, ConfigDict


class Judge(StrEnum):
    RULE = "rule"
    CLAUDE = "claude"
    HUMAN = "human"


class Answer(BaseModel):
    """判断の答え。判断ごとに、決めることを項目として足す。"""

    model_config = ConfigDict(extra="forbid", frozen=True)

    reason: str
    """そう決めた理由。"""


@dataclass(frozen=True)
class Question:
    """Claude に聞く文と、見せる画像。"""

    text: str
    images: tuple[Path, ...] = ()


@dataclass(frozen=True, kw_only=True)
class DecisionPoint[Material: BaseModel, A: Answer]:
    """結果を左右する判断 1 か所。同じ材料を、選ばれた役に渡して答えをもらう。"""

    name: str
    title: str
    answer_type: type[A]
    default_judge: Judge
    rule: Callable[[Material], A] | None = None
    """しきい値と式で決める。無ければ、人だけが決められる。"""
    question: Callable[[Material], Question] | None = None
    """Claude への聞き方。答えを使えないときは規則で決めるので、rule も要る。"""
    find_fault: Callable[[Material, A], str | None] | None = None
    """答えが材料と食い違っている所を、文で返す。無ければ None。人と Claude の答えを確かめる。"""
    has_page: bool = False
    """人が答えるための、ブラウザーのページがあるか。"""

    def judges(self) -> tuple[Judge, ...]:
        """任せられる役。"""
        judges = [Judge.HUMAN]
        if self.rule is not None:
            judges.append(Judge.RULE)
        if self.question is not None:
            judges.append(Judge.CLAUDE)
        return tuple(judges)
