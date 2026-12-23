"""不動産会社を DB に登録するコマンド。登録する画面は無いので、管理する人が動かす。

会社の人を Cognito のグループ company に入れてから、backend/ で動かす。

    uv run python -m app.companies.register <会社名> <その人の Cognito のユーザー ID>
"""

import argparse
from uuid import UUID

from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.database import engine


def main() -> None:
    arguments = _parse_arguments()
    company = insert(Company).values(name=arguments.name, cognito_sub=str(arguments.cognito_sub))
    with Session(engine) as session, session.begin():
        session.execute(
            company.on_conflict_do_update(
                index_elements=[Company.cognito_sub], set_={"name": company.excluded.name}
            )
        )
    print(f"{arguments.name} を登録しました")


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.companies.register",
        description="不動産会社を DB に登録する。登録してある会社なら、会社名を書き換える。",
    )
    parser.add_argument("name", help="会社名")
    # メールアドレスと取り違えたら、ここで止まる
    parser.add_argument("cognito_sub", type=UUID, help="Cognito のユーザー ID（sub）")
    return parser.parse_args()


if __name__ == "__main__":
    main()
