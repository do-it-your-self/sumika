"""長い資料から、質問に関係する節だけを選ぶ。"""

import asyncio
import logging
from collections import defaultdict
from dataclasses import replace

from anthropic import APIError, AsyncAnthropic
from pydantic import BaseModel, ValidationError

from app.chat.evidence import Evidence
from app.chat.schemas import ChatQuestion, ChatTurn
from app.chat.sections import Section, gather_into_documents, split_into_sections
from app.chat.word_match import WordMatcher
from app.settings import settings

logger = logging.getLogger(__name__)

# 言葉の一致と、見出しの、それぞれから選ぶ節の数
CHOSEN = 8
# 質問の言葉と、言い換えの、それぞれで一致した節を合わせるときに、比べる数
COMPARED = 20
# 順位の差を、どれだけゆるやかに効かせるか。大きいほど、両方で見つかった節が上に来る
RANK_SOFTENING = 20

# 「それ」が何を指すかが分かるように、質問に添える、前のやり取りの数と、答えの長さ（文字）
TURNS_FOR_CONTEXT = 2
ANSWER_LENGTH_FOR_CONTEXT = 300

# 見出しの一覧に載せる、本文の出だしの長さ（文字）
OPENING_LENGTH = 30

# 探すのを待つ長さ（秒）。過ぎたら、質問の言葉の一致だけで選ぶ
SEARCH_TIMEOUT = 6
MAX_TOKENS = 1000

REPHRASE = (
    "内見に来た人の質問の答えを、不動産会社や設計者が書いた家の資料から、言葉の一致で探します。"
    "資料に出てきそうな専門の言葉、材料名、設備名、言い換えを、15 個まで挙げてください。"
)
CHOOSE = (
    "家の資料の、節の番号と見出しと出だしです。"
    "後ろの質問に答えるのに要る節の番号を、関係の深い順に、"
    f"{CHOSEN} 個まで選んでください。\n\n"
)


class Rephrasing(BaseModel):
    words: list[str]


class Choice(BaseModel):
    numbers: list[int]


async def narrow_down(
    client: AsyncAnthropic,
    evidence: Evidence,
    question: ChatQuestion,
    history: list[ChatTurn],
) -> Evidence:
    """資料が短ければ、そのまま返す。長ければ、質問に関係する節だけにする。

    1 つも見つからなければ、家の概要が書かれていることの多い、前の方の節にする。
    """
    length = sum(len(document.body) for document in evidence.documents)
    if length <= settings.chat_whole_documents_length:
        return evidence
    sections, matcher = await asyncio.to_thread(_prepare, evidence)
    asked = _describe(question, history)
    rephrased, chosen = await asyncio.gather(
        _ask(client, REPHRASE + "\n\n" + asked, Rephrasing),
        _ask(client, CHOOSE + _list_headings(sections) + "\n\n" + asked, Choice),
    )
    rankings = [matcher.closest(question.question, COMPARED)]
    if rephrased:
        rankings.append(matcher.closest(" ".join(rephrased.words), COMPARED))
    found = set(_merge(rankings)[:CHOSEN])
    if chosen:
        found.update(number for number in chosen.numbers[:CHOSEN] if 0 <= number < len(sections))
    numbers = sorted(found) or range(min(CHOSEN, len(sections)))
    documents = gather_into_documents(sections[number] for number in numbers)
    return replace(evidence, documents=documents)


def _prepare(evidence: Evidence) -> tuple[list[Section], WordMatcher]:
    sections = split_into_sections(evidence.documents)
    return sections, WordMatcher(
        f"{section.document.title}\n{section.whole_text}" for section in sections
    )


def _describe(question: ChatQuestion, history: list[ChatTurn]) -> str:
    turns = min(TURNS_FOR_CONTEXT, settings.chat_history_turns)
    older = max(0, len(history) - turns)
    lines = []
    for turn in history[older:]:
        lines += [f"前の質問：{turn.question}", f"答え：{turn.answer[:ANSWER_LENGTH_FOR_CONTEXT]}"]
    return "\n".join([*lines, f"質問：{question.question}"])


def _list_headings(sections: list[Section]) -> str:
    return "\n".join(
        f"{number} {_name(section)}：{section.text[:OPENING_LENGTH]}".replace("\n", " ")
        for number, section in enumerate(sections)
    )


def _name(section: Section) -> str:
    return "｜".join(
        [section.document.title, *(heading.lstrip("# ") for heading in section.headings)]
    )


async def _ask[Reply: BaseModel](
    client: AsyncAnthropic, text: str, reply: type[Reply]
) -> Reply | None:
    """探す手がかりを、AI に聞く。得られなくても、質問には答えられるので、None にして進む。"""
    try:
        message = await client.with_options(timeout=SEARCH_TIMEOUT, max_retries=0).messages.parse(
            model=settings.chat_search_model,
            max_tokens=MAX_TOKENS,
            # 考えさせると、見つかる節は増えないのに、待ち時間が延びる
            thinking={"type": "disabled"},
            output_config={"effort": "low"},
            output_format=reply,
            messages=[{"role": "user", "content": text}],
        )
    except (APIError, ValidationError):
        logger.exception("資料を探す手がかりを、AI の API から受け取れませんでした")
        return None
    return message.parsed_output


def _merge(rankings: list[list[int]]) -> list[int]:
    """いくつかの順位を 1 つにまとめる。どれでも上にあるものほど、上に来る。"""
    scores: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, number in enumerate(ranking):
            scores[number] += 1 / (RANK_SOFTENING + rank)
    return sorted(scores, key=lambda number: -scores[number])
