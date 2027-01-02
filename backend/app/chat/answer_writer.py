"""AI が書いた答えを、段落と、段落ごとの根拠に分ける。"""

import re
from collections.abc import Iterator

from app.chat.prompt import GENERAL_KNOWLEDGE_MARK, SCREEN_MARK, STAFF_MARK
from app.chat.schemas import (
    AnswerBasis,
    AnswerText,
    Basis,
    DocumentBasis,
    GeneralKnowledgeBasis,
    ScreenBasis,
)

# 段落の先頭に書かれ、その段落の根拠の種類を示す印
KIND_MARKS: dict[str, Basis] = {
    GENERAL_KNOWLEDGE_MARK: GeneralKnowledgeBasis(),
    SCREEN_MARK: ScreenBasis(),
}

PARAGRAPH_MARKS = (*KIND_MARKS, STAFF_MARK)

# 答えの先頭に STAFF_MARK があるときに、AI の文の代わりに出す文
CANNOT_ANSWER = "この質問にはお答えできません"

# 段落の切れ目は、空いた行か、段落の先頭に付く印。
# 資料の印は、切れ目ではなく、今の段落の根拠になる
BREAK_OR_MARK = re.compile(
    rf"\s*\n\s*\n\s*|\s*(?P<mark>{'|'.join(map(re.escape, PARAGRAPH_MARKS))})\s*"
    r"|【資料 ?(?P<document>\d+(?:-\d+)?)】"
)
UNFINISHED_DOCUMENT_MARK = re.compile(r"(?:【(?:資(?:料 ?(?:\d+-?\d*)?)?)?)?\Z")


class AnswerWriter:
    """答えは、根拠の違う文ごとのブロックに分かれて届く。ブロックと段落の切れ目は、そろっていない。"""

    def __init__(self, documents: dict[str, DocumentBasis]) -> None:
        # 資料の印に書かれる番号ごとの、資料
        self._documents = documents
        self._paragraph = 0
        self._paragraph_is_empty = True
        # 切れ目や印の途中かもしれないので、まだ出していない文
        self._pending = ""
        # 今のブロックの、文を出した段落と、根拠
        self._block_paragraphs: list[int] = []
        self._block_bases: list[Basis] = []
        self._sent_bases: set[tuple[int, Basis]] = set()
        # 答えの全部か一部を、担当者に任せた
        self.is_left_to_staff = False
        # 決まった文を出したので、AI が続きを書いても出さない
        self._is_closed = False

    @property
    def bases(self) -> list[Basis]:
        """ここまでに出した、答え全体の根拠。"""
        return [basis for _, basis in self._sent_bases]

    def start_block(self) -> None:
        self._block_paragraphs = []
        self._block_bases = []

    def add_text(self, text: str) -> Iterator[AnswerText | AnswerBasis]:
        if self._is_closed:
            return
        self._pending += text
        while found := BREAK_OR_MARK.search(self._pending):
            yield from self._write(self._pending[: found.start()])
            self._pending = self._pending[found.end() :]
            if found["document"]:
                yield from self._attach_document(found["document"])
                continue
            self._start_paragraph()
            if found["mark"] == STAFF_MARK:
                self.is_left_to_staff = True
                if self._paragraph == 0:
                    yield AnswerText(paragraph=0, text=CANNOT_ANSWER)
                    self._pending = ""
                    self._is_closed = True
                    return
            elif found["mark"]:
                yield from self._attach(self._paragraph, KIND_MARKS[found["mark"]])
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

    def _attach_document(self, number: str) -> Iterator[AnswerBasis]:
        # 渡していない番号が書かれることもある。印だけを消す
        if number in self._documents:
            yield from self._attach(self._paragraph, self._documents[number])

    def _attach(self, paragraph: int, basis: Basis) -> Iterator[AnswerBasis]:
        if (paragraph, basis) not in self._sent_bases:
            self._sent_bases.add((paragraph, basis))
            yield AnswerBasis(paragraph=paragraph, basis=basis)


def _split_unfinished_break(text: str) -> tuple[str, str]:
    """今出してよい文と、続きが届くまで、切れ目や印かどうかが分からない末尾に分ける。"""
    unfinished = max(
        *(
            length
            for mark in PARAGRAPH_MARKS
            for length in range(len(mark))
            if text.endswith(mark[:length])
        ),
        len(UNFINISHED_DOCUMENT_MARK.search(text)[0]),
    )
    ready = text[: len(text) - unfinished].rstrip()
    return ready, text[len(ready) :]
