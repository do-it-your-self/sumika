"""Claude API のキーを聞いて、backend/.env の ANTHROPIC_API_KEY に入れる。

使い方（backend で）: uv run python scripts/set_claude_key.py
"""

import sys
from getpass import getpass
from pathlib import Path

NAME = "ANTHROPIC_API_KEY"
BACKEND = Path(__file__).resolve().parent.parent


def main() -> None:
    # getpass なので、貼り付けたキーは画面にもシェルの履歴にも残らない
    key = getpass("Claude API のキーを貼り付けて Enter（画面には出ません）: ").strip()
    if not key.startswith("sk-ant-") or not key.isascii() or not key.isprintable() or " " in key:
        sys.exit("sk-ant- で始まるキーではないので、何も書き込みませんでした。")

    env = BACKEND / ".env"
    source = BACKEND / ".env.example"
    if env.exists():
        source = env
    lines = source.read_text(encoding="utf-8").splitlines()
    kept = [line for line in lines if not line.startswith(f"{NAME}=")]
    env.write_text("\n".join([*kept, f"{NAME}={key}"]) + "\n", encoding="utf-8", newline="\n")
    print(f"{env} に {NAME} を入れました。")


if __name__ == "__main__":
    main()
