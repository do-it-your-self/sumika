"""値を足すときと人が選ぶときに、どの値を採用にするかを決める。

1 つの対象の 1 つの種類で、採用中の値は多くても 1 つにする。DB はこれを確かめないので、
書き込む間は対象の行に鍵をかけ、同じ対象の事実を 2 つの処理が同時に変えないようにする。
"""

from collections import defaultdict
from collections.abc import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.facts.models import Entity, Fact

# 前にある出どころの値を、先に採用する
ADOPTION_ORDER = ("human_input", "measured_3dgs", "ai_estimate")


def add_fact(session: Session, fact: Fact) -> None:
    """値を足し、採用にするか候補にするかを決める。

    採用中の値が無いか、採用中の値より出どころの順が後でなければ採用にし、前の値は候補に戻す。
    同じ出どころの同じ道具（method の tool）で前に入れた値は、測り直しとみて置き換える。
    """
    _lock_subject(session, fact)
    in_use = _facts_in_use(session, fact)
    adopted = _find_adopted(in_use)
    replaced = _find_same_tool(in_use, fact)

    if adopted is None:
        fact.status = "adopted"
    elif adopted is replaced or _comes_first(fact, adopted):
        adopted.status = "candidate"
        fact.status = "adopted"
    else:
        fact.status = "candidate"
    if replaced is not None:
        replaced.status = "superseded"
        fact.supersedes_id = replaced.id
    session.add(fact)


def adopt_fact(session: Session, fact: Fact) -> None:
    """その値を採用にし、前に採用していた値は候補に戻す。"""
    _lock_subject(session, fact)
    # 鍵を待つ間に、ほかの処理が状態を変えていることがある
    session.refresh(fact)
    adopted = _find_adopted(_facts_in_use(session, fact))
    if adopted is not None:
        adopted.status = "candidate"
    fact.status = "adopted"


def adopted_facts(session: Session, entity_ids: Iterable[int]) -> dict[int, dict[str, Fact]]:
    """採用中の値を、対象の ID と事実の種類で引けるようにして返す。"""
    facts: dict[int, dict[str, Fact]] = defaultdict(dict)
    rows = session.scalars(
        select(Fact)
        .where(Fact.subject_entity_id.in_(entity_ids), Fact.status == "adopted")
        .order_by(Fact.key)
    )
    for fact in rows:
        facts[fact.subject_entity_id][fact.key] = fact
    return facts


def _lock_subject(session: Session, fact: Fact) -> None:
    session.execute(select(Entity.id).where(Entity.id == fact.subject_entity_id).with_for_update())


def _facts_in_use(session: Session, fact: Fact) -> Sequence[Fact]:
    """同じ対象の同じ種類で、採用中か候補の値。古い順。"""
    return session.scalars(
        select(Fact)
        .where(
            Fact.subject_entity_id == fact.subject_entity_id,
            Fact.key == fact.key,
            Fact.status.in_(("adopted", "candidate")),
        )
        .order_by(Fact.id)
    ).all()


def _find_adopted(facts: Sequence[Fact]) -> Fact | None:
    for fact in facts:
        if fact.status == "adopted":
            return fact
    return None


def _find_same_tool(facts: Sequence[Fact], new: Fact) -> Fact | None:
    tool = new.method.get("tool")
    if tool is None:
        return None
    for fact in reversed(facts):
        if fact.source == new.source and fact.method.get("tool") == tool:
            return fact
    return None


def _comes_first(new: Fact, adopted: Fact) -> bool:
    return ADOPTION_ORDER.index(new.source) <= ADOPTION_ORDER.index(adopted.source)
