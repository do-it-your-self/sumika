"""答えの根拠にする、物件の資料、窓とドアの値と位置、会社が描いた部屋。"""

from dataclasses import dataclass

from anthropic.types import DocumentBlockParam
from anthropic.types.citations_delta import Citation

from app.chat.measurements import Measurement
from app.chat.schemas import Basis, DocumentBasis, DocumentPage

# これより長い題名の文書を渡すと、AI の API は質問ごと断る
MAX_TITLE_LENGTH = 500


@dataclass(frozen=True)
class FilePage:
    """資料に添えたファイルの、1 ページ。"""

    id: int
    page_number: int
    # 資料の中で、何番目のファイルか
    position: int
    # 質問した人に見せるもの。元のファイルを見られない人には、付けない
    shown: DocumentPage | None = None


@dataclass(frozen=True)
class HouseDocument:
    """物件の資料の、本文か、添えたファイルの 1 ページ。中身は Markdown。"""

    id: int
    title: str
    body: str
    # 長い資料から、質問に関係する所だけを抜き出したもの
    is_excerpt: bool = False
    # 添えたファイルの、1 ページの中身を文章にしたもの。資料の本文なら None
    page: FilePage | None = None

    @property
    def number(self) -> str:
        """段落の先頭に付ける印に書く番号。ページは 12-34 のように、資料の番号の後ろに付ける。"""
        if self.page:
            return f"{self.id}-{self.page.id}"
        return str(self.id)

    @property
    def context(self) -> str:
        """AI に、題名と一緒に伝えること。"""
        notes = [f"資料 {self.number}"]
        if self.page:
            notes.append(
                f"資料に添えた {self.page.position} つ目のファイルの、"
                f"{self.page.page_number} ページ目を文章にしたもの"
            )
        if self.is_excerpt:
            notes.append("長い資料から、質問に関係しそうな所だけを抜き出したもの")
        return "。".join(notes)

    @property
    def basis(self) -> DocumentBasis:
        basis = DocumentBasis(document_id=self.id, title=self.title)
        if self.page:
            basis = basis.model_copy(update={"page": self.page.shown})
        return basis


@dataclass(frozen=True)
class Evidence:
    documents: list[HouseDocument]
    measurements: list[Measurement]

    def as_blocks(self) -> list[DocumentBlockParam]:
        """AI に渡す形。資料を 1 件ずつ並べ、最後に、窓とドアのことを 1 つの文書にまとめて置く。"""
        blocks: list[DocumentBlockParam] = [
            {
                "type": "document",
                "title": document.title[:MAX_TITLE_LENGTH],
                "context": document.context,
                "source": {"type": "text", "media_type": "text/plain", "data": document.body},
                "citations": {"enabled": True},
            }
            for document in self.documents
        ]
        if self.measurements:
            blocks.append(
                {
                    "type": "document",
                    "title": "窓とドアの一覧と、会社が描いた部屋",
                    "source": {
                        "type": "content",
                        "content": [
                            {"type": "text", "text": measurement.text}
                            for measurement in self.measurements
                        ],
                    },
                    "citations": {"enabled": True},
                }
            )
        # 抜き出した資料は、質問ごとに変わるので、残しておいても使われない
        if blocks and not any(document.is_excerpt for document in self.documents):
            # 同じ家について続けて聞かれたときに、ここまでを読み直す時間と費用を減らす
            blocks[-1]["cache_control"] = {"type": "ephemeral"}
        return blocks

    def bases_of(self, citation: Citation) -> list[Basis]:
        """AI が示した場所を、どの資料か、どの値かに直す。場所は、as_blocks の並びの番号で届く。"""
        if citation.document_index < len(self.documents):
            return [self.documents[citation.document_index].basis]
        cited = self.measurements[citation.start_block_index : citation.end_block_index]
        return [measurement.basis for measurement in cited]
