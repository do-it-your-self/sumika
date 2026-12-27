"""物件概要の形。DB では縛らず、入れてよい値は、ここで決める。

どの項目も、空のままでよい。まだ入れていないものは null か空の一覧で、「なし」とは分ける。
"""

from datetime import date
from typing import Annotated, Literal, Self

from pydantic import (
    AfterValidator,
    BaseModel,
    BeforeValidator,
    Field,
    FiniteFloat,
    StringConstraints,
    model_validator,
)
from pydantic_core import PydanticCustomError

from app.property_overview.equipment import Equipment


def _blank_to_none(value: object) -> object:
    if isinstance(value, str) and not value.strip():
        return None
    return value


def _drop_repeats[T](values: list[T]) -> list[T]:
    return list(dict.fromkeys(values))


Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]
OptionalText = Annotated[Text | None, BeforeValidator(_blank_to_none)]
Yen = Annotated[int, Field(ge=0, le=999_999_999_999)]


class Fee(BaseModel):
    """金額か、賃料の何か月分かで決める費用。0 なら「なし」。"""

    unit: Annotated[Literal["yen", "months"], Field(description="yen：円。months：賃料の何か月分")]
    amount: Annotated[FiniteFloat, Field(ge=0, le=999_999_999_999)]

    @model_validator(mode="after")
    def check_yen_is_whole(self) -> Self:
        if self.unit == "yen" and not self.amount.is_integer():
            raise PydanticCustomError("fractional_yen", "円の金額に、小数は使えません")
        return self


class Station(BaseModel):
    """最寄りの駅。"""

    line: Annotated[OptionalText, Field(description="路線")] = None
    name: Annotated[Text, Field(description="駅")]
    walk_minutes: Annotated[int | None, Field(ge=1, le=999, description="徒歩の分数")] = None


TenancyCondition = Literal[
    "pets_negotiable",
    "two_people",
    "children",
    "room_sharing",
    "instruments_negotiable",
    "office_use",
    "no_guarantor",
    "women_only",
]


class PropertyOverview(BaseModel):
    """物件概要。"""

    # 交通
    stations: Annotated[list[Station], Field(max_length=10)] = []

    # 費用
    management_fee_yen: Annotated[
        Yen | None, Field(description="管理費・共益費（1 か月、円）。0 なら「なし」")
    ] = None
    deposit: Annotated[Fee | None, Field(description="敷金")] = None
    key_money: Annotated[Fee | None, Field(description="礼金")] = None
    guarantee_deposit: Annotated[Fee | None, Field(description="保証金")] = None
    renewal_fee: Annotated[Fee | None, Field(description="更新料")] = None
    fire_insurance: Annotated[OptionalText, Field(description="火災保険")] = None
    guarantor_company: Annotated[OptionalText, Field(description="保証会社")] = None
    other_costs: Annotated[OptionalText, Field(description="ほかの諸費用")] = None

    # 建物
    building_type: Annotated[
        Literal["mansion", "apartment", "house"] | None,
        Field(description="mansion：マンション。apartment：アパート。house：一戸建て"),
    ] = None
    structure: Annotated[
        Literal[
            "wood", "light_steel", "steel", "rc", "src", "precast_concrete", "alc", "concrete_block"
        ]
        | None,
        Field(description="構造。rc：鉄筋コンクリート造。src：鉄骨鉄筋コンクリート造"),
    ] = None
    building_floors: Annotated[int | None, Field(ge=1, le=999, description="建物の階数")] = None
    floor: Annotated[int | None, Field(ge=1, le=999, description="部屋の階")] = None
    built_month: Annotated[
        str | None,
        Field(pattern=r"^(18|19|20)\d{2}-(0[1-9]|1[0-2])$", description="築年月。例：2018-10"),
    ] = None
    direction: Annotated[
        Literal[
            "north",
            "northeast",
            "east",
            "southeast",
            "south",
            "southwest",
            "west",
            "northwest",
        ]
        | None,
        Field(description="向き"),
    ] = None
    total_units: Annotated[int | None, Field(ge=1, le=99_999, description="総戸数")] = None
    parking: Annotated[OptionalText, Field(description="駐車場")] = None

    # 契約
    move_in: Annotated[
        Literal["immediate", "negotiable", "scheduled"] | None,
        Field(description="入居できる時期。scheduled なら、move_in_on の日から"),
    ] = None
    move_in_on: date | None = None
    transaction_role: Annotated[
        Literal["owner", "agent", "broker"] | None,
        Field(description="取引態様。owner：貸主（売却なら売主）。agent：代理。broker：仲介"),
    ] = None
    contract_type: Annotated[
        Literal["ordinary_lease", "fixed_term_lease"] | None,
        Field(
            description="契約の種類。ordinary_lease：普通借家契約。fixed_term_lease：定期借家契約"
        ),
    ] = None
    contract_period: Annotated[OptionalText, Field(description="契約の期間。例：2 年")] = None
    conditions: Annotated[
        list[TenancyCondition], AfterValidator(_drop_repeats), Field(description="入居の条件")
    ] = []

    # 設備
    equipment: Annotated[list[Equipment], AfterValidator(_drop_repeats)] = []

    @model_validator(mode="after")
    def check_related_items(self) -> Self:
        if self.floor and self.building_floors and self.floor > self.building_floors:
            raise PydanticCustomError(
                "floor_above_building", "部屋の階が、建物の階数より上になっています"
            )
        if (self.move_in == "scheduled") != (self.move_in_on is not None):
            raise PydanticCustomError(
                "move_in_date", "入居できる日は、日付を指定するときだけ入れてください"
            )
        return self
