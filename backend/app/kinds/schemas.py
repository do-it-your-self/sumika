from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

EntityType = Literal["scan", "level", "space", "object", "opening", "relation", "photo"]
ValueType = Literal["number", "text", "enum", "vec3", "polygon_xz", "plane", "oriented_box", "ids"]


class FactKeyDetail(BaseModel):
    """事実の種類。"""

    model_config = ConfigDict(from_attributes=True)

    key: str
    applies_to: Annotated[list[EntityType], Field(description="付けられる対象")]
    value_type: Annotated[
        ValueType,
        Field(
            description=(
                "値の形。number：数。text：文字列。enum：values のどれか。vec3：[x, y, z]。"
                "polygon_xz：床の上の [x, z] の並び。plane：{normal, point}。"
                "oriented_box：{center, axes, size}。ids：entities の ID の並び"
            )
        ),
    ]
    unit: str | None
    ja: str
    values: Annotated[list[str] | None, Field(description="enum の、取りうる値")]


class RelationKindDetail(BaseModel):
    """関係の種類。"""

    model_config = ConfigDict(from_attributes=True)

    kind: str
    ja: str
    symmetric: Annotated[bool, Field(description="主と相手を入れ替えても同じ関係か")]
    about: str
