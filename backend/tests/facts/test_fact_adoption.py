from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import pytest
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.database import engine
from app.facts.adoption import add_fact, adopt_fact
from app.facts.models import Entity, Fact
from tests.sample_scan import NOW, save_entity


def width(entity_id: int, source: str, tool: str | None = None) -> Fact:
    return Fact(
        subject_entity_id=entity_id,
        key="opening.width_m",
        value=1.0,
        unit="m",
        source=source,
        method={"tool": tool},
        created_at=NOW,
        created_by="sample",
    )


@pytest.fixture
def opening(session: Session) -> Entity:
    return save_entity(session, None, "opening")


@pytest.mark.parametrize(
    ("first", "second", "first_status", "second_status"),
    [
        ("measured_3dgs", "human_input", "candidate", "adopted"),
        ("ai_estimate", "measured_3dgs", "candidate", "adopted"),
        ("ai_estimate", "human_input", "candidate", "adopted"),
        ("human_input", "measured_3dgs", "adopted", "candidate"),
        ("human_input", "ai_estimate", "adopted", "candidate"),
        ("measured_3dgs", "ai_estimate", "adopted", "candidate"),
        ("human_input", "human_input", "candidate", "adopted"),
    ],
)
def test_human_comes_before_3dgs_and_3dgs_before_ai(
    session: Session,
    opening: Entity,
    first: str,
    second: str,
    first_status: str,
    second_status: str,
):
    facts = [width(opening.id, first), width(opening.id, second)]
    for fact in facts:
        add_fact(session, fact)

    assert [fact.status for fact in facts] == [first_status, second_status]
    assert [fact.supersedes_id for fact in facts] == [None, None]


def test_measuring_again_with_the_same_tool_replaces_the_value(session: Session, opening: Entity):
    first = width(opening.id, "measured_3dgs", tool="a")
    other_tool = width(opening.id, "measured_3dgs", tool="b")
    other_source = width(opening.id, "ai_estimate", tool="a")
    other_opening = width(save_entity(session, None, "opening").id, "measured_3dgs", tool="a")
    second = width(opening.id, "measured_3dgs", tool="a")
    for fact in (first, other_tool, other_source, other_opening, second):
        add_fact(session, fact)
        session.flush()

    assert (first.status, second.status) == ("superseded", "adopted")
    assert (other_tool.status, other_source.status) == ("candidate", "candidate")
    assert other_opening.status == "adopted"
    assert second.supersedes_id == first.id


def test_replacing_a_candidate_leaves_the_adopted_value(session: Session, opening: Entity):
    human = width(opening.id, "human_input")
    first = width(opening.id, "ai_estimate", tool="a")
    second = width(opening.id, "ai_estimate", tool="a")
    for fact in (human, first, second):
        add_fact(session, fact)
        session.flush()

    assert [human.status, first.status, second.status] == ["adopted", "superseded", "candidate"]
    assert second.supersedes_id == first.id


def test_adopting_a_candidate_returns_the_adopted_value_to_candidate(
    session: Session, opening: Entity
):
    human = width(opening.id, "human_input")
    measured = width(opening.id, "measured_3dgs")
    height = width(opening.id, "human_input")
    height.key = "opening.height_m"
    for fact in (human, measured, height):
        add_fact(session, fact)
        session.flush()

    adopt_fact(session, measured)

    assert [human.status, measured.status, height.status] == ["candidate", "adopted", "adopted"]


@pytest.fixture
def committed_opening_id() -> Iterator[int]:
    """別の接続からも見えるように、取り消さずに書き込んだ対象。テストのあとで消す。"""
    with Session(engine) as session:
        entity_id = save_entity(session, None, "opening").id
        session.commit()
    yield entity_id
    with Session(engine) as session:
        session.execute(delete(Fact).where(Fact.subject_entity_id == entity_id))
        session.execute(delete(Entity).where(Entity.id == entity_id))
        session.commit()


def statuses_of(entity_id: int) -> list[str]:
    with Session(engine) as session:
        query = select(Fact.status).where(Fact.subject_entity_id == entity_id).order_by(Fact.id)
        return list(session.scalars(query))


def test_values_added_at_the_same_time_leave_one_adopted(committed_opening_id: int):
    def add_from_another_connection() -> None:
        with Session(engine) as other:
            add_fact(other, width(committed_opening_id, "human_input"))
            other.commit()

    with ThreadPoolExecutor() as executor, Session(engine) as session:
        add_fact(session, width(committed_opening_id, "human_input"))
        session.flush()
        waiting = executor.submit(add_from_another_connection)
        with pytest.raises(TimeoutError):
            waiting.result(timeout=0.5)
        session.commit()
        waiting.result(timeout=10)

    assert statuses_of(committed_opening_id) == ["candidate", "adopted"]


def test_values_adopted_at_the_same_time_leave_one_adopted(committed_opening_id: int):
    with Session(engine) as session:
        facts = [width(committed_opening_id, "human_input") for _ in range(2)]
        for fact in facts:
            add_fact(session, fact)
            session.flush()
        candidate_id, adopted_id = [fact.id for fact in facts]
        session.commit()

    def adopt_from_another_connection() -> None:
        with Session(engine) as other:
            adopt_fact(other, other.get_one(Fact, adopted_id))
            other.commit()

    with ThreadPoolExecutor() as executor, Session(engine) as session:
        adopt_fact(session, session.get_one(Fact, candidate_id))
        session.flush()
        waiting = executor.submit(adopt_from_another_connection)
        with pytest.raises(TimeoutError):
            waiting.result(timeout=0.5)
        session.commit()
        waiting.result(timeout=10)

    assert statuses_of(committed_opening_id) == ["candidate", "adopted"]
