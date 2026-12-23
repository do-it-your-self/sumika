import shutil
from pathlib import Path
from tempfile import TemporaryDirectory

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.database import engine
from scripts.create_branch_database import BACKEND, database_name, undo_newer_migrations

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


def test_name_the_database_after_the_branch():
    assert database_name("sumika", "feature/4-User.login") == "sumika_feature_4_user_login"


def test_leave_room_for_the_test_database_in_the_name():
    assert len(f"{database_name('sumika', 'feature/' + 'a' * 80)}_test") <= 63


def test_undo_migrations_that_the_branch_does_not_have(alembic_config: Config):
    head = ScriptDirectory.from_config(alembic_config).get_current_head()
    with TemporaryDirectory() as folder:
        main_versions = Path(folder) / "versions"
        shutil.copytree(BACKEND / "migrations/versions", main_versions)
        (main_versions / "newer.py").write_text(NEWER_MIGRATION.format(head=head))
        main_config = Config(BACKEND / "alembic.ini")
        main_config.set_main_option("version_locations", str(main_versions))
        command.upgrade(main_config, "head")

        undo_newer_migrations(engine.url, main_versions)

    # このブランチのモデルと、DB のテーブルが合っている
    command.check(alembic_config)
