from alembic import command
from alembic.config import Config


def test_migrations_match_the_models(alembic_config: Config):
    """モデルだけを直して、マイグレーションを作り忘れると失敗する。"""
    command.check(alembic_config)
