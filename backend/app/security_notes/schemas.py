from typing import Annotated, Literal

from pydantic import BaseModel, Field

Severity = Literal["high", "medium", "low"]


class SecurityNote(BaseModel):
    """窓かドア 1 つについての、防犯の指摘。"""

    object_id: int
    name: Annotated[str, Field(description="窓 3 など。チャットと同じ番号")]
    severity: Severity
    evidence: Annotated[list[str], Field(description="重さの根拠にした値の文")]
    text: Annotated[str | None, Field(description="指摘の文。まだ書いていなければ null")]


class UnmeasuredOpening(BaseModel):
    """外の地面からの高さを測れていないので、重さを決められない窓やドア。"""

    object_id: int
    name: str


class SecurityNotes(BaseModel):
    notes: Annotated[list[SecurityNote], Field(description="重い順")]
    unmeasured: list[UnmeasuredOpening]
