"""main 以外のブランチのために、DB と backend/.env を用意する。

.env の無いフォルダーで、setup.ps1 が動かす。
どのブランチも同じ DB を使うと、テーブルを変えたブランチを起動したあと、main が起動できなくなる。
そこで、main の DB のコピーを、ブランチごとに持たせる。

使い方（backend で）: uv run python scripts/create_branch_database.py
"""

import os
import re
import subprocess
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from sqlalchemy import URL, create_engine, make_url, text

BACKEND = Path(__file__).resolve().parent.parent


def main() -> None:
    # git worktree で分けたフォルダーからでも、おおもとのフォルダーを指す
    repository = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent
    template = repository / "backend/.env"
    if not template.exists():
        template = BACKEND / ".env.example"
    settings = template.read_text(encoding="utf-8")
    address = re.search(r"^DATABASE_URL=[\"']?([^\"'\s]+)", settings, re.MULTILINE)[1]

    main_url = make_url(address)
    url = main_url.set(database=database_name(main_url.database, git("branch", "--show-current")))
    if not database_exists(url):
        copy_database(main_url.database, url)
    undo_newer_migrations(url, repository / "backend/migrations/versions")

    # 途中で失敗したら、次もここまでやり直せるように、最後に書く
    settings = settings.replace(address, url.render_as_string(hide_password=False))
    (BACKEND / ".env").write_text(settings, encoding="utf-8", newline="\n")
    print(f"このブランチは、{main_url.database} をコピーした {url.database} を使います。")


def git(*arguments: str) -> str:
    result = subprocess.run(
        ["git", "-C", BACKEND, *arguments], check=True, stdout=subprocess.PIPE, encoding="utf-8"
    )
    return result.stdout.strip()


def database_name(main_database: str, branch: str) -> str:
    # PostgreSQL の名前は 63 文字まで。テスト用の DB が末尾に付ける _test の分も空ける
    return f"{main_database}_{re.sub(r'[^a-z0-9]', '_', branch.lower())}"[:58]


def database_exists(url: URL) -> bool:
    with create_engine(url.set(database="postgres")).connect() as connection:
        query = text("SELECT count(*) FROM pg_database WHERE datname = :name")
        return connection.scalar(query, {"name": url.database}) == 1


def copy_database(source: str, url: URL) -> None:
    user, name = url.username, url.database
    # つなぐと、pg_dump の失敗に気づけない。先に書き出して、書き出せたときだけ DB を作る
    script = (
        f"pg_dump -U {user} --file /tmp/{name}.sql {source}"
        f" && createdb -U {user} {name}"
        f" && psql -U {user} --quiet --output /dev/null --file /tmp/{name}.sql {name}"
        f" && rm /tmp/{name}.sql"
    )
    # PostgreSQL のコマンドは、この PC には無いことがあるので、DB のコンテナの中で動かす
    compose = ["docker", "compose", "--file", BACKEND.parent / "compose.yaml"]
    subprocess.run([*compose, "exec", "-T", "db", "sh", "-c", script], check=True)


def undo_newer_migrations(url: URL, main_versions: Path) -> None:
    """main より古いブランチのために、そのブランチに無いマイグレーションを、コピーから取り消す。"""
    config = Config(BACKEND / "alembic.ini")
    known = revisions(config)
    with create_engine(url).connect() as connection:
        applied = MigrationContext.configure(connection).get_current_heads()
    if set(applied) <= set(known):
        return

    # 取り消し方はこのブランチに無いので、main のファイルを使う
    config.set_main_option("version_locations", str(main_versions))
    newest_known = next((name for name in revisions(config) if name in known), "base")
    # .env はまだ無いので、マイグレーションがつなぐ先は、ここで渡す DB だけになる
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    command.downgrade(config, newest_known)


def revisions(config: Config) -> list[str]:
    """新しい順"""
    return [script.revision for script in ScriptDirectory.from_config(config).walk_revisions()]


if __name__ == "__main__":
    main()
