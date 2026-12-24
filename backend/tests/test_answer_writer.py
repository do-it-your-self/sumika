from app.chat.answer_writer import AnswerWriter
from app.chat.schemas import (
    AnswerBasis,
    AnswerText,
    Basis,
    DocumentBasis,
    FactBasis,
    GeneralKnowledgeBasis,
    ScreenBasis,
)

DOCUMENT = DocumentBasis(document_id=1, title="設計の資料")
EQUIPMENT = DocumentBasis(document_id=20, title="設備の一覧")
WIDTH = FactBasis(fact_id=2, name="窓の幅", source="measured_3dgs", objects=())
GENERAL = GeneralKnowledgeBasis()
SCREEN = ScreenBasis()

# 文の並びが str、根拠の並びが list。AI の答えの、1 つのブロックに届いたもの
Block = tuple[str | list[Basis], ...]


def write(*blocks: Block) -> list[tuple[str, list[Basis]]]:
    """ブロックを順に渡し、段落ごとの文と根拠にまとめる。"""
    writer = AnswerWriter({"1": DOCUMENT, "20": EQUIPMENT, "20-5": EQUIPMENT})
    pieces = []
    for block in blocks:
        writer.start_block()
        for part in block:
            if isinstance(part, str):
                pieces += writer.add_text(part)
            else:
                pieces += writer.add_bases(part)
    pieces += writer.finish()

    texts: dict[int, str] = {}
    bases: dict[int, list[Basis]] = {}
    for piece in pieces:
        if isinstance(piece, AnswerText):
            texts[piece.paragraph] = texts.get(piece.paragraph, "") + piece.text
        if isinstance(piece, AnswerBasis):
            bases.setdefault(piece.paragraph, []).append(piece.basis)
    # 番号は、0 から抜けずに並ぶ
    assert list(texts) == list(range(len(texts)))
    assert bases.keys() <= texts.keys()
    return [(text, bases.get(paragraph, [])) for paragraph, text in texts.items()]


def test_paragraphs_have_their_own_bases():
    answer = write(
        ("サッシは",),
        ("アルミと樹脂の複合です", [DOCUMENT]),
        ("。\n\n幅は",),
        ("約 2.00 m", [WIDTH]),
        ("です。",),
        ("\n\n騒音のことは、分かりません。\n",),
    )

    assert answer == [
        ("サッシはアルミと樹脂の複合です。", [DOCUMENT]),
        ("幅は約 2.00 mです。", [WIDTH]),
        ("騒音のことは、分かりません。", []),
    ]


def test_general_knowledge_is_told_by_the_mark():
    """印は、段落の途中や、それだけの行にあっても、そこから一般の知識になる。"""
    expected = [("幅は約 2.00 m です。", [WIDTH]), ("広い窓は明るいです。", [GENERAL])]

    for separator in (
        "\n\n【一般知識】",
        "\n【一般知識】 ",
        "【一般知識】",
        "\n\n【一般知識】\n\n",
    ):
        answer = write(("幅は約 2.00 m です。", [WIDTH]), (f"{separator}広い窓は明るいです。",))
        assert answer == expected


def test_screen_is_told_by_the_mark():
    answer = write(("【画面】白い壁です。\n\n【一般知識】漆喰は湿気を吸います。",))

    assert answer == [("白い壁です。", [SCREEN]), ("漆喰は湿気を吸います。", [GENERAL])]


def test_document_is_told_by_the_mark_without_a_citation():
    answer = write(
        ("【資料 1】梁は杉です。\n\n【資料 1】【資料 20】\n\n塗装と",),
        ("給湯器のことです。", [EQUIPMENT]),
        ("\n\n幅は約 2.00 m です。", [WIDTH]),
        ("\n\n【一般知識】杉は軽い木です。【資料20】\n\n以上です。【資料 20-5】",),
    )

    assert answer == [
        ("梁は杉です。", [DOCUMENT]),
        ("塗装と給湯器のことです。", [DOCUMENT, EQUIPMENT]),
        ("幅は約 2.00 m です。", [WIDTH]),
        ("杉は軽い木です。", [GENERAL, EQUIPMENT]),
        ("以上です。", [EQUIPMENT]),
    ]


def test_mark_of_an_unknown_document_is_only_removed():
    assert write(("【資料 3】梁は杉です。",)) == [("梁は杉です。", [])]


def test_answer_is_the_same_wherever_the_text_is_cut():
    text = (
        "幅は\n約 2.00 m です。\n\n【一般知識】広い窓は、\n明るいです。\n \n【一般】ではない段落。"
        "\n\n【資料 1】【資料 20-5】【資料】の段落。【画面】白く見えます。【画】ではない。"
    )
    expected = [
        ("幅は\n約 2.00 m です。", []),
        ("広い窓は、\n明るいです。", [GENERAL]),
        ("【一般】ではない段落。", []),
        ("【資料】の段落。", [DOCUMENT, EQUIPMENT]),
        ("白く見えます。【画】ではない。", [SCREEN]),
    ]

    assert write(tuple(text)) == expected
    for position in range(len(text)):
        assert write((text[:position], text[position:])) == expected


def test_basis_of_a_block_belongs_to_every_paragraph_it_touches():
    expected = [("前の段落です。", []), ("幅は 2 m。", [WIDTH]), ("高さは 1 m。", [WIDTH])]

    text = "\n\n幅は 2 m。\n\n高さは 1 m。"
    assert write(("前の段落です。",), (text, [WIDTH])) == expected
    # 根拠が、文より先に届いたとき
    assert write(("前の段落です。",), ([WIDTH], text)) == expected


def test_same_basis_is_told_once_per_paragraph():
    answer = write(
        ("幅は 2 m で、", [WIDTH, WIDTH]), ("2 m の幅です。\n\n", [WIDTH]), ("幅。", [WIDTH])
    )

    assert answer == [("幅は 2 m で、2 m の幅です。", [WIDTH]), ("幅。", [WIDTH])]
