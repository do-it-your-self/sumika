from app.settings import Settings


def test_only_the_database_is_required():
    """ログインの設定が無い .env でも、ログインの要らない所は使える。"""
    Settings(_env_file=None, database_url="postgresql+psycopg://localhost/sumika")
