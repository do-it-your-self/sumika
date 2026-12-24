import re
import shutil
from collections.abc import Iterator
from pathlib import Path
from tempfile import TemporaryDirectory

import pytest
from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.database import engine
from scripts.create_branch_database import (
    VERSIONS,
    config_for,
    database_name,
    has_unknown_migrations,
    undo_newer_migrations,
)

NEWER_MIGRATION = """
import sqlalchemy as sa
from alembic import op

revision = "newer_in_main"
down_revision = "{head}"


def upgrade():
    op.create_table("notes", sa.Column("id", sa.Integer(), primary_key=True))


def downgrade():
    op.drop_table("notes")
"""


@pytest.fixture
def main_versions(alembic_config: Config) -> Iterator[Path]:
    """main にだけあるマイグレーションを DB に入れ、main のマイグレーションのフォルダーを返す。"""
    head = ScriptDirectory.from_config(alembic_config).get_current_head()
    with TemporaryDirectory() as folder:
        versions = Path(folder) / "versions"
        shutil.copytree(VERSIONS, versions)
        (versions / "newer.py").write_text(NEWER_MIGRATION.format(head=head))
        command.upgrade(config_for(versions), "head")
        yield versions
        command.downgrade(config_for(versions), head)


def test_name_the_database_after_the_branch():
    name = database_name("sumika", "feature/4-User.login")
    assert re.fullmatch("sumika_feature_4_user_login_[0-9a-f]{6}", name)


@pytest.mark.parametrize(
    ("branch", "similar"),
    [
        ("feature/ログイン", "feature/メニュー"),
        ("feature/a-b", "feature/a/b"),
        (f"feature/{'a' * 80}-b", f"feature/{'a' * 80}-c"),
    ],
)
def test_give_similar_branches_different_databases(branch: str, similar: str):
    assert database_name("sumika", branch) != database_name("sumika", similar)


def test_avoid_the_test_database_of_another_branch():
    assert not database_name("sumika", "feature/login-test").endswith("_test")


def test_leave_room_for_the_test_database_in_the_name():
    assert len(f"{database_name('sumika', 'feature/' + 'a' * 80)}_test") <= 63


def test_find_migrations_that_neither_the_branch_nor_main_has(main_versions: Path):
    assert not has_unknown_migrations(engine.url, main_versions)
    assert has_unknown_migrations(engine.url, VERSIONS)


def test_undo_migrations_that_the_branch_does_not_have(main_versions: Path, alembic_config: Config):
    undo_newer_migrations(engine.url, main_versions)

    # このブランチのモデルと、DB のテーブルが合っている
    command.check(alembic_config)
