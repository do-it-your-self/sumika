import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, event, insert, select
from sqlalchemy.orm import ORMExecuteState, Session

from app.database import engine
from app.users.current_user import find_or_create_user
from app.users.models import User
from tests.cognito_tokens import login_as


@pytest.mark.usefixtures("cognito_keys")
def test_user_is_created_at_the_first_request(client: TestClient, session: Session):
    first = client.get("/api/users/me", headers=login_as("person-1"))
    again = client.get("/api/users/me", headers=login_as("person-1"))
    other = client.get("/api/users/me", headers=login_as("person-2"))

    users = {user.cognito_sub: user.id for user in session.scalars(select(User))}
    assert set(users) == {"person-1", "person-2"}
    assert first.json() == again.json() == {"id": users["person-1"]}
    assert other.json() == {"id": users["person-2"]}


@pytest.mark.usefixtures("cognito_keys")
def test_company_does_not_become_a_user(client: TestClient, session: Session):
    response = client.get("/api/users/me", headers=login_as("company-1", groups=["company"]))

    assert response.status_code == 403
    assert response.json() == {"detail": "一般ユーザーだけが使えます"}
    assert session.scalars(select(User)).all() == []


def test_requests_at_the_same_time_share_one_user(session: Session):
    """画面は、ログインした直後に、いくつもの API を同時に呼ぶことがある。"""

    @event.listens_for(session, "do_orm_execute")
    def let_another_request_create_it_first(state: ORMExecuteState) -> None:
        if state.is_insert:
            with engine.begin() as another_request:
                another_request.execute(insert(User).values(cognito_sub="busy-person"))

    try:
        user = find_or_create_user("busy-person", session)

        rows = session.scalars(select(User).where(User.cognito_sub == "busy-person")).all()
        assert rows == [user]
    finally:
        with engine.begin() as connection:
            connection.execute(delete(User).where(User.cognito_sub == "busy-person"))
