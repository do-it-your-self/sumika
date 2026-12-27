from datetime import UTC, datetime
from typing import Annotated, Literal, Self

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    FiniteFloat,
    StringConstraints,
    field_validator,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.property_categories.schemas import CategoryDetail
from app.property_overview.schemas import PropertyOverview

DealType = Annotated[Literal["rent", "sale"], Field(description="rent：賃貸。sale：売却")]
RequiredText = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1)]


class NewPropertyScan(BaseModel):
    """物件に付けるスキャン。"""

    splat_file_id: Annotated[int, Field(description="見せる Splat のファイル")]
    label: Annotated[RequiredText, Field(description="内見の画面に出す名前")]
    is_default: Annotated[bool, Field(description="内見で最初に見せるか")]


class PropertyBasics(BaseModel):
    """登録するときに入れて、あとからも直せるもの。"""

    name: RequiredText
    address: RequiredText
    deal_type: DealType
    price_yen: Annotated[
        int | None, Field(ge=0, description="価格（円）。賃貸なら 1 か月分。未定なら null")
    ]
    layout: Annotated[RequiredText, Field(description="間取り。2LDK など")]
    floor_area_m2: Annotated[FiniteFloat, Field(gt=0, description="広さ（㎡）")]


class NewProperty(PropertyBasics):
    """登録する物件。"""

    published: bool
    listed_at: Annotated[
        AwareDatetime,
        # 年の打ち間違いと、DB には入っても、読み戻せない日時を断る
        Field(
            ge=datetime(2000, 1, 1, tzinfo=UTC),
            lt=datetime(9999, 1, 1, tzinfo=UTC),
            description="掲載を始める日時",
        ),
    ]
    scans: Annotated[list[NewPropertyScan], Field(min_length=1)]

    @model_validator(mode="after")
    def check_scans(self) -> Self:
        if len({scan.splat_file_id for scan in self.scans}) < len(self.scans):
            raise PydanticCustomError("repeated_scan", "同じスキャンを 2 回選べません")
        if sum(scan.is_default for scan in self.scans) != 1:
            raise PydanticCustomError(
                "default_scan", "最初に見せるスキャンを、1 つだけ選んでください"
            )
        return self


class PropertyInformation(PropertyBasics):
    """物件の情報。直すときは、変えないものも含めて、全部を送る。"""

    overview: PropertyOverview
    category_ids: Annotated[list[int], Field(description="物件に付けるカテゴリー")]


class Publication(BaseModel):
    """物件を公開するか。"""

    published: bool


class PropertyScanDetail(BaseModel):
    """物件に付いているスキャン。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    scan_id: int
    splat_file_id: int
    label: str
    is_default: bool


class PropertyDetail(BaseModel):
    """登録した物件。"""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    address: str
    deal_type: DealType
    price_yen: int | None
    layout: str
    floor_area_m2: float
    published: bool
    listed_at: datetime
    created_at: Annotated[
        datetime | None,
        Field(description="登録した日時。記録し始める前に登録した物件では null"),
    ]
    updated_at: Annotated[datetime | None, Field(description="物件の情報を最後に直した日時")]
    scans: list[PropertyScanDetail]
    image_ids: Annotated[
        list[int], Field(description="物件の画像。足した順に並び、1 枚目を一覧のサムネイルに使う")
    ]
    overview: PropertyOverview
    categories: Annotated[list[CategoryDetail], Field(description="付いているカテゴリー。作った順")]

    @field_validator("overview", mode="before")
    @classmethod
    def fill_missing_overview(cls, overview: object) -> object:
        """まだ入れていない物件では、どの項目も空にして返す。"""
        if overview is None:
            return PropertyOverview()
        return overview


class ShowableScan(BaseModel):
    """内見で見せられるスキャン。同じスキャンに Splat が 2 つあれば、2 つに分かれる。"""

    splat_file_id: int
    splat_file_name: Annotated[
        str, Field(description="Splat のファイル名。バージョンの見分けに使う")
    ]
    scan_name: str
    photo_id: Annotated[int | None, Field(description="最初に撮った写真")]
