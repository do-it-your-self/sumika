"""main 以外のブランチのために、DB と backend/.env を用意する。

.env の無いフォルダーで、setup.ps1 が動かす。
どのブランチも同じ DB を使うと、テーブルを変えたブランチを起動したあと、main が起動できなくなる。
そこで、main の DB のコピーを、ブランチごとに持たせる。

使い方（backend で）: uv run python scripts/create_branch_database.py
"""

import hashlib
import os
import re
import subprocess
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.runtime.migration import MigrationContext
from alembic.script import ScriptDirectory
from dotenv import dotenv_values
from sqlalchemy import URL, create_engine, make_url, text

BACKEND = Path(__file__).resolve().parent.parent
VERSIONS = BACKEND / "migrations/versions"


def main() -> None:
    # git worktree で分けたフォルダーからでも、おおもとのフォルダーを指す
    repository = Path(git("rev-parse", "--path-format=absolute", "--git-common-dir")).parent
    template = repository / "backend/.env"
    if not template.exists():
        template = BACKEND / ".env.example"
    settings = template.read_text(encoding="utf-8")
    # あとで書いてある文字のまま置き換えるので、${…} は展開しない
    address = dotenv_values(template, interpolate=False)["DATABASE_URL"]

    main_url = make_url(address)
    main_versions = repository / "backend/migrations/versions"
    url = main_url.set(database=database_name(main_url.database, git("branch", "--show-current")))
    if not database_exists(url):
        if has_unknown_migrations(main_url, main_versions):
            sys.exit(
                "main の DB に、ほかのブランチで変えたテーブルが残っています。"
                "main のフォルダーで setup.bat を動かし、"
                "案内のとおりに直してから、もう一度動かしてください。"
            )
        copy_database(main_url.database, url)
    undo_newer_migrations(url, main_versions)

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
    name = f"{main_database}_{re.sub(r'[^a-z0-9]', '_', branch.lower())}"
    # 記号や日本語は _ になり、長い名前は切れるので、似た名前のブランチはハッシュで分ける
    branch_hash = hashlib.sha256(branch.encode()).hexdigest()[:6]
    # PostgreSQL の名前は 63 文字まで。テスト用の DB が末尾に付ける _test の分も空ける
    return f"{name[:51]}_{branch_hash}"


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


def has_unknown_migrations(url: URL, main_versions: Path) -> bool:
    """このブランチにも main にも無いマイグレーションが、DB に入っているか"""
    return not applied_revisions(url) <= {*revisions(VERSIONS), *revisions(main_versions)}


def undo_newer_migrations(url: URL, main_versions: Path) -> None:
    """main より古いブランチのために、そのブランチに無いマイグレーションを、コピーから取り消す。"""
    known = revisions(VERSIONS)
    if applied_revisions(url) <= set(known):
        return

    # 取り消し方はこのブランチに無いので、main のファイルを使う
    newest_known = next((name for name in revisions(main_versions) if name in known), "base")
    # .env はまだ無いので、マイグレーションがつなぐ先は、ここで渡す DB だけになる
    os.environ["DATABASE_URL"] = url.render_as_string(hide_password=False)
    command.downgrade(config_for(main_versions), newest_known)


def applied_revisions(url: URL) -> set[str]:
    with create_engine(url).connect() as connection:
        return set(MigrationContext.configure(connection).get_current_heads())


def revisions(versions: Path) -> list[str]:
    """新しい順"""
    scripts = ScriptDirectory.from_config(config_for(versions))
    return [script.revision for script in scripts.walk_revisions()]


def config_for(versions: Path) -> Config:
    """versions のフォルダーにあるマイグレーションを使う設定"""
    config = Config(BACKEND / "alembic.ini")
    config.set_main_option("version_locations", str(versions))
    return config


if __name__ == "__main__":
    main()
