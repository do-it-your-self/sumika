"""まだ持ち主の無いスキャンを、会社のものにするコマンド。

持ち主は、物件に付けたときに決まる。物件に付ける前に決めておきたいときに、backend/ で動かす。

    uv run python -m app.scans.assign_owner <会社の人の Cognito のユーザー ID> <スキャンのキー> ...
"""

import argparse
import sys
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.database import engine
from app.scans.models import Scan


class OwnerNotAssignable(Exception):
    """会社かスキャンが無いか、スキャンがもう別の会社のものになっている。"""


def main() -> None:
    arguments = _parse_arguments()
    try:
        with Session(engine) as session, session.begin():
            company = _find_company(session, str(arguments.cognito_sub))
            for key in arguments.scan_keys:
                _assign(session, company, key)
            name = company.name
    except OwnerNotAssignable as error:
        sys.exit(str(error))
    print(f"{'、'.join(arguments.scan_keys)} を {name} のものにしました")


def _find_company(session: Session, cognito_sub: str) -> Company:
    company = session.scalars(
        select(Company).where(Company.cognito_sub == cognito_sub)
    ).one_or_none()
    if company is None:
        raise OwnerNotAssignable("この ID の会社は登録されていません")
    return company


def _assign(session: Session, company: Company, key: str) -> None:
    scan = session.scalars(select(Scan).where(Scan.key == key).with_for_update()).one_or_none()
    if scan is None:
        raise OwnerNotAssignable(f"{key} というスキャンはありません")
    if scan.company_id not in (None, company.id):
        raise OwnerNotAssignable(f"{key} は、もう別の会社のものです")
    scan.company_id = company.id


def _parse_arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="python -m app.scans.assign_owner",
        description="まだ持ち主の無いスキャンを会社のものにする。1 つでも断られたら何も変えない。",
    )
    # メールアドレスと取り違えたら、ここで止まる
    parser.add_argument("cognito_sub", type=UUID, help="会社の人の Cognito のユーザー ID（sub）")
    parser.add_argument("scan_keys", nargs="+", help="スキャンのキー")
    return parser.parse_args()


if __name__ == "__main__":
    main()
