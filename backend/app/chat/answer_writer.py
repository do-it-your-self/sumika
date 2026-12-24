"""AI が書いた答えを、段落と、段落ごとの根拠に分ける。"""

import re
from collections.abc import Iterator

from app.chat.prompt import GENERAL_KNOWLEDGE_MARK
from app.chat.schemas import AnswerBasis, AnswerText, Basis, GeneralKnowledgeBasis

# 段落の切れ目は、空いた行か、一般の知識で書いたことを示す印
BREAK = re.compile(rf"\s*\n\s*\n\s*|\s*(?P<mark>{re.escape(GENERAL_KNOWLEDGE_MARK)})\s*")


class AnswerWriter:
    """答えは、根拠の違う文ごとのブロックに分かれて届く。ブロックと段落の切れ目は、そろっていない。"""

    def __init__(self) -> None:
        self._paragraph = 0
        self._paragraph_is_empty = True
        # 切れ目の途中かもしれないので、まだ出していない文
        self._pending = ""
        # 今のブロックの、文を出した段落と、根拠
        self._block_paragraphs: list[int] = []
        self._block_bases: list[Basis] = []
        self._sent_bases: set[tuple[int, Basis]] = set()

    def start_block(self) -> None:
        self._block_paragraphs = []
        self._block_bases = []

    def add_text(self, text: str) -> Iterator[AnswerText | AnswerBasis]:
        self._pending += text
        while found := BREAK.search(self._pending):
            yield from self._write(self._pending[: found.start()])
            self._pending = self._pending[found.end() :]
            self._start_paragraph()
            if found["mark"]:
                yield from self._attach(self._paragraph, GeneralKnowledgeBasis())
        ready, self._pending = _split_unfinished_break(self._pending)
        yield from self._write(ready)

    def add_bases(self, bases: list[Basis]) -> Iterator[AnswerBasis]:
        """今のブロックの根拠を、ブロックの文がかかる段落のすべてに付ける。"""
        self._block_bases += bases
        for paragraph in self._block_paragraphs:
            for basis in bases:
                yield from self._attach(paragraph, basis)

    def finish(self) -> Iterator[AnswerText | AnswerBasis]:
        yield from self._write(self._pending.rstrip())

    def _start_paragraph(self) -> None:
        if not self._paragraph_is_empty:
            self._paragraph += 1
            self._paragraph_is_empty = True

    def _write(self, text: str) -> Iterator[AnswerText | AnswerBasis]:
        if self._paragraph_is_empty:
            text = text.lstrip()
        if not text:
            return
        self._paragraph_is_empty = False
        yield AnswerText(paragraph=self._paragraph, text=text)
        if self._paragraph not in self._block_paragraphs:
            self._block_paragraphs.append(self._paragraph)
            # 根拠が、文より先に届いていたとき
            for basis in self._block_bases:
                yield from self._attach(self._paragraph, basis)

    def _attach(self, paragraph: int, basis: Basis) -> Iterator[AnswerBasis]:
        if (paragraph, basis) not in self._sent_bases:
            self._sent_bases.add((paragraph, basis))
            yield AnswerBasis(paragraph=paragraph, basis=basis)


def _split_unfinished_break(text: str) -> tuple[str, str]:
    """今出してよい文と、続きが届くまで、切れ目かどうかが分からない末尾に分ける。"""
    mark = GENERAL_KNOWLEDGE_MARK
    unfinished = max(length for length in range(len(mark)) if text.endswith(mark[:length]))
    ready = text[: len(text) - unfinished].rstrip()
    return ready, text[len(ready) :]
