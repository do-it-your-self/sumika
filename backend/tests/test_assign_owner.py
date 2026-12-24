"""スキャンを会社のものにするコマンド。"""

import sys
from pathlib import Path

import pytest
from sqlalchemy import Connection
from sqlalchemy.orm import Session

from app.companies.models import Company
from app.scans import assign_owner
from tests.sample_scan import SampleScan, save, save_sample_scan

COGNITO_SUB = "0f6c1c52-5a0e-4f0c-9d0e-3b7f0a1d2c3e"


@pytest.fixture
def company(session: Session) -> Company:
    company = save(session, Company(cognito_sub=COGNITO_SUB, name="見本不動産"))
    session.commit()
    return company


@pytest.fixture(autouse=True)
def use_test_connection(connection: Connection, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(assign_owner, "engine", connection)


def run(monkeypatch: pytest.MonkeyPatch, cognito_sub: str, *keys: str) -> None:
    monkeypatch.setattr(sys, "argv", ["assign_owner", cognito_sub, *keys])
    assign_owner.main()


def test_scans_without_an_owner_are_given_to_the_company(
    session: Session, sample: SampleScan, company: Company, monkeypatch: pytest.MonkeyPatch
):
    # もう一度動かしても、同じ会社なら断らない
    for _ in range(2):
        run(monkeypatch, COGNITO_SUB, sample.scan.key)

    session.refresh(sample.scan)
    assert sample.scan.company_id == company.id


def test_scan_of_another_company_is_not_taken(
    session: Session,
    image_dir: Path,
    sample: SampleScan,
    company: Company,
    owner: Company,
    monkeypatch: pytest.MonkeyPatch,
):
    unowned = save_sample_scan(session, "another-house", image_dir).scan
    sample.scan.company_id = owner.id
    session.commit()

    with pytest.raises(SystemExit, match="もう別の会社のものです"):
        run(monkeypatch, COGNITO_SUB, unowned.key, sample.scan.key)

    session.expire_all()
    assert (unowned.company_id, sample.scan.company_id) == (None, owner.id)


@pytest.mark.usefixtures("company")
def test_unknown_scan_or_company_is_refused(sample: SampleScan, monkeypatch: pytest.MonkeyPatch):
    with pytest.raises(SystemExit, match="no-such-house というスキャンはありません"):
        run(monkeypatch, COGNITO_SUB, "no-such-house")
    with pytest.raises(SystemExit, match="会社は登録されていません"):
        run(monkeypatch, COGNITO_SUB.replace("0", "1"), sample.scan.key)
