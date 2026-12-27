"""根拠の値を、AI に指摘の文にしてもらう。"""

import logging
import re

from anthropic import APIError, AsyncAnthropic
from fastapi import HTTPException
from pydantic import BaseModel, ValidationError

from app.security_notes.assessment import AssessedOpening
from app.security_notes.saved_texts import basis_of
from app.settings import settings

logger = logging.getLogger(__name__)

# AI が考える分も含む
MAX_TOKENS = 8000

SYSTEM_PROMPT = """\
あなたは、不動産会社の担当者に、家の窓とドアの防犯の指摘を書く役です。
窓とドアごとに、決まった重さ（high は高、medium は中、low は低）と、根拠の値を渡します。

- 1 つにつき、1 文か 2 文で、窓やドアがどんな状態にあるかを書きます。
  例：「外の地面に立ったまま届く高さにあります。」
  「物置に上がると、そのまま手が届く高さです。」
- 数字は、1 つも書きません。根拠の値は、画面が文の下に並べて出します。
  窓やドアの幅や高さは、重さに関係しないので書きません。「〜ため」「重さ」のような、理由の形にもしません。
- 重さは、規則で決めてあります。変えたり、疑ったりしません。
- 根拠に無いことは書きません。
  鍵、雨戸、面格子、上の階の足場、人通りは測っていないので、あるとも無いとも書きません。
- 「安全」「危険」と言い切りません。low は、地面と見つかった足場からは高い、という意味だけです。
- 入る方法や手順は書きません。
- 一部だけを測った値かもしれないものは、現地で確かめるように書きます。
- です・ます調の、ふつうの文だけで書きます。
- 窓やドアの番号と、重さの言葉は、画面に出ているので書きません。

id は、渡した番号をそのまま返します。
"""


class WrittenNote(BaseModel):
    id: int
    text: str


class WrittenNotes(BaseModel):
    notes: list[WrittenNote]


async def write_texts(client: AsyncAnthropic, openings: list[AssessedOpening]) -> dict[int, str]:
    """指摘の文を、窓とドアの ID で引けるようにして返す。書かれなかったものは入らない。"""
    listed = [f"id {opening.opening_id}\n{basis_of(opening)}" for opening in openings]
    try:
        message = await client.messages.parse(
            model=settings.chat_model,
            max_tokens=MAX_TOKENS,
            output_config={"effort": "low"},
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": "\n\n".join(listed)}],
            output_format=WrittenNotes,
        )
    except (APIError, ValidationError) as error:
        logger.exception("AI の API から指摘の文を受け取れませんでした")
        raise HTTPException(502, "指摘の文を作れませんでした") from error
    if message.parsed_output is None:
        logger.error("AI が指摘の文を書きませんでした（%s）", message.stop_reason)
        raise HTTPException(502, "指摘の文を作れませんでした")
    asked = {opening.opening_id for opening in openings}
    return {
        note.id: note.text.strip()
        for note in message.parsed_output.notes
        if note.id in asked and _is_usable(note.text)
    }


def _is_usable(text: str) -> bool:
    """AI が書いた数字は、測った値と違うことがあるので、数字の入った文は使わない。"""
    return bool(text.strip()) and not re.search(r"\d", text)
