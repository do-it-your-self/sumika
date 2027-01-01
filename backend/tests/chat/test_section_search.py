import asyncio
from typing import Any

import httpx2
import pytest

from app.chat import section_search
from app.chat.evidence import Evidence, HouseDocument
from app.chat.schemas import ChatQuestion, ChatTurn
from app.chat.section_search import narrow_down
from app.chat.sections import MAX_SECTION_LENGTH, split_into_sections
from app.settings import settings
from tests.fake_ai import FakeAi, error_event

DESIGN = HouseDocument(
    id=11,
    title="設計の資料",
    body="# 1 階\n## 居間\n梁を見せる仕上げにした。\n## 台所\n食洗機は無い。\n"
    "# 2 階\n断熱材はグラスウール。",
)
REPAIRS = HouseDocument(id=12, title="修繕の履歴", body="# 給湯器\n2020 年に交換。")
EVIDENCE = Evidence([DESIGN, REPAIRS], [])


@pytest.fixture
def ai() -> FakeAi:
    return FakeAi()


@pytest.fixture(autouse=True)
def every_document_is_long(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "chat_whole_documents_length", 10)


def search(
    ai: FakeAi,
    question: str,
    evidence: Evidence = EVIDENCE,
    history: list[ChatTurn] | None = None,
) -> Evidence:
    asked = ChatQuestion(question=question)
    return asyncio.run(narrow_down(ai.client(), evidence, asked, history or []))


def bodies(evidence: Evidence) -> dict[int, str]:
    return {document.id: document.body for document in evidence.documents}


def test_short_documents_are_given_whole(ai: FakeAi, monkeypatch: pytest.MonkeyPatch):
    length = len(DESIGN.body) + len(REPAIRS.body)
    monkeypatch.setattr(settings, "chat_whole_documents_length", length)

    assert search(ai, "食洗機は？") is EVIDENCE
    assert ai.searches == []

    monkeypatch.setattr(settings, "chat_whole_documents_length", length - 1)
    ai.will_suggest([], [])
    assert search(ai, "食洗機は？") != EVIDENCE


@pytest.mark.parametrize(
    ("question", "words", "numbers", "found"),
    [
        # 質問と同じ言葉のある節
        ("食洗機は？", [], [], {11: "# 1 階\n## 台所\n食洗機は無い。"}),
        # AI が言い換えた言葉のある節
        ("冬は寒い？", ["断熱材"], [], {11: "# 2 階\n断熱材はグラスウール。"}),
        # AI が見出しから選んだ節
        ("お湯は出る？", [], [3], {12: "# 給湯器\n2020 年に交換。"}),
        # 選んだ順ではなく、資料の並びで渡す
        (
            "冬は寒い？",
            ["断熱材"],
            [3, 0],
            {
                11: "# 1 階\n## 居間\n梁を見せる仕上げにした。\n\n# 2 階\n断熱材はグラスウール。",
                12: "# 給湯器\n2020 年に交換。",
            },
        ),
        # 無い番号は、使わない
        ("食洗機は？", [], [-1, 4], {11: "# 1 階\n## 台所\n食洗機は無い。"}),
    ],
)
def test_only_related_sections_are_given(
    ai: FakeAi, question: str, words: list[str], numbers: list[int], found: dict[int, str]
):
    ai.will_suggest(words, numbers)

    assert bodies(search(ai, question)) == found


@pytest.mark.parametrize(
    ("body", "question"),
    [("# 居間\nＬＤＫは２０畳。", "LDKは？"), ("# 居間\nLDKは20畳。", "ＬＤＫは？")],
)
def test_full_width_and_half_width_letters_are_the_same(ai: FakeAi, body: str, question: str):
    ai.will_suggest([], [])
    # 見つからないときに渡す、前の方の節には入らない所に置く
    filler = "".join(f"# 部屋 {number}\n窓がある。\n" for number in range(section_search.CHOSEN))
    evidence = Evidence([HouseDocument(id=1, title="資料", body=filler + body)], [])

    assert bodies(search(ai, question, evidence)) == {1: body}


def test_beginning_is_given_when_nothing_is_found(ai: FakeAi):
    body = "\n".join(f"# 部屋 {number}\n窓がある。" for number in range(100))
    ai.will_suggest([], [])

    found = search(ai, "どう？", Evidence([HouseDocument(id=1, title="部屋", body=body)], []))

    expected = [f"# 部屋 {number}\n窓がある。" for number in range(section_search.CHOSEN)]
    assert bodies(found) == {1: "\n\n".join(expected)}


def test_excerpt_is_told_to_the_ai(ai: FakeAi):
    ai.will_suggest([], [3])

    found = search(ai, "お湯は出る？")

    [block] = found.as_blocks()
    assert block["title"] == "修繕の履歴"
    assert block["context"].startswith("資料 12。長い資料から")
    assert found.documents[0].basis == REPAIRS.basis
    # 質問ごとに変わるものを残しても、費用が増えるだけになる
    assert "cache_control" not in block
    assert "cache_control" in EVIDENCE.as_blocks()[-1]


def test_ai_is_asked_with_the_headings_and_the_last_turns(
    ai: FakeAi, monkeypatch: pytest.MonkeyPatch
):
    monkeypatch.setattr(settings, "chat_search_model", "another-model")
    ai.will_suggest([], [])
    history = [ChatTurn(f"質問 {number}", f"答え {number}" + "あ" * 1000) for number in range(3)]

    search(ai, "それはいつ？", history=history)

    assert [request["model"] for request in ai.searches] == ["another-model"] * 2
    texts = [request["messages"][0]["content"] for request in ai.searches]
    for text in texts:
        assert text.endswith("質問：それはいつ？")
        assert "質問 0" not in text
        assert "前の質問：質問 1\n答え：答え 1" in text
        assert len(text) < 1200
    assert "\n1 設計の資料｜1 階｜台所：食洗機は無い。\n" in "".join(texts)

    ai.searches.clear()
    monkeypatch.setattr(settings, "chat_history_turns", 0)
    search(ai, "それはいつ？", history=history)
    assert all("前の質問" not in str(request["messages"]) for request in ai.searches)


@pytest.mark.parametrize(
    "response",
    [
        lambda _: httpx2.Response(529, json=error_event("overloaded_error")),
        lambda _: httpx2.Response(
            200,
            json={
                "id": "msg_test",
                "type": "message",
                "role": "assistant",
                "model": "test-model",
                "content": [{"type": "text", "text": '{"words": ["断'}],
                "stop_reason": "max_tokens",
                "stop_sequence": None,
                "usage": {"input_tokens": 1, "output_tokens": 1},
            },
        ),
    ],
)
def test_words_of_the_question_are_searched_even_when_the_ai_fails(ai: FakeAi, response: Any):
    ai.respond_to_search = response

    assert bodies(search(ai, "食洗機は？")) == {11: "# 1 階\n## 台所\n食洗機は無い。"}


def test_number_of_sections_is_limited(ai: FakeAi):
    body = "\n".join(f"# 窓 {number}\n窓の幅は {number} m。" for number in range(100))
    ai.will_suggest(["窓の幅"], list(range(100)))

    found = search(ai, "窓の幅は？", Evidence([HouseDocument(id=1, title="窓", body=body)], []))

    assert 1 <= bodies(found)[1].count("# 窓") <= section_search.CHOSEN * 2


@pytest.mark.parametrize(
    ("body", "sections"),
    [
        ("見出しの無い文。", [((), "見出しの無い文。")]),
        ("前書き\n# 見出し\n本文", [((), "前書き"), (("# 見出し",), "本文")]),
        # 下の段から上の段に戻ると、前の見出しは、かからない
        ("# あ\n### い\nう\n## え\nお", [(("# あ", "### い"), "う"), (("# あ", "## え"), "お")]),
        ("# 手順\n```\n# これは見出しではない\n```", None),
        ("#見出しではない", [((), "#見出しではない")]),
        # 長すぎるときは、段落で分ける
        (f"# 長い\n{'あ' * 500}\n\n{'い' * 500}", [("# 長い", "あ" * 500), ("# 長い", "い" * 500)]),
        (
            "う" * (MAX_SECTION_LENGTH + 1),
            [((), "う" * MAX_SECTION_LENGTH), ((), "う")],
        ),
    ],
)
def test_document_is_split_by_headings(body: str, sections: list | None):
    found = split_into_sections([HouseDocument(id=1, title="資料", body=body)])

    if sections is None:
        assert [section.headings for section in found] == [("# 手順",)]
        return
    expected = []
    for headings, text in sections:
        if isinstance(headings, str):
            headings = (headings,)
        expected.append((headings, text))
    assert [(section.headings, section.text) for section in found] == expected
