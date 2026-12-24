"""物件の資料を、探す単位の節に分ける。選んだ節を、資料の形に戻す。"""

import re
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, replace

from app.chat.evidence import HouseDocument

# 1 つの節の長さの目安（文字）。見出しの間がこれより長いと、段落で分ける
MAX_SECTION_LENGTH = 800

HEADING = re.compile(r" {0,3}(?P<marks>#{1,6})[ \t]+\S")
CODE_FENCE = re.compile(r" {0,3}(?:```|~~~)")
PARAGRAPH_BREAK = re.compile(r"\n\s*\n")


@dataclass(frozen=True)
class Section:
    document: HouseDocument
    # この節にかかる見出しの行。上の段の見出しから並べる
    headings: tuple[str, ...]
    text: str

    @property
    def whole_text(self) -> str:
        return "\n".join([*self.headings, self.text]).strip()


def split_into_sections(documents: Iterable[HouseDocument]) -> list[Section]:
    return [
        Section(document, headings, text)
        for document in documents
        for headings, body in _split_by_heading(document.body)
        for text in _split_by_length(body)
    ]


def gather_into_documents(sections: Iterable[Section]) -> list[HouseDocument]:
    """同じ資料の節を 1 件にまとめる。節は、もとの並びで渡す。"""
    texts: dict[HouseDocument, list[str]] = {}
    for section in sections:
        texts.setdefault(section.document, []).append(section.whole_text)
    return [
        replace(document, body="\n\n".join(found), is_excerpt=True)
        for document, found in texts.items()
    ]


def _split_by_heading(body: str) -> Iterator[tuple[tuple[str, ...], str]]:
    headings: list[tuple[int, str]] = []
    lines: list[str] = []
    in_code = False
    for line in body.splitlines():
        if CODE_FENCE.match(line):
            in_code = not in_code
        heading = HEADING.match(line)
        if in_code or not heading:
            lines.append(line)
            continue
        yield tuple(text for _, text in headings), "\n".join(lines)
        level = len(heading["marks"])
        headings = [(above, text) for above, text in headings if above < level]
        headings.append((level, line.strip()))
        lines = []
    yield tuple(text for _, text in headings), "\n".join(lines)


def _split_by_length(text: str) -> Iterator[str]:
    """段落をつなげて、目安の長さまでの節にする。1 つで長すぎる段落は、途中で切る。"""
    joined = ""
    for paragraph in PARAGRAPH_BREAK.split(text):
        if joined and len(joined) + len(paragraph) > MAX_SECTION_LENGTH:
            yield joined
            joined = ""
        joined = f"{joined}\n\n{paragraph}".strip()
        while len(joined) > MAX_SECTION_LENGTH:
            yield joined[:MAX_SECTION_LENGTH]
            joined = joined[MAX_SECTION_LENGTH:]
    if joined:
        yield joined
