"""アクセスキーを聞いて、AWS CLI のプロファイル sumika-profile を作る。

使い方: uv run --no-project python infra/scripts/set_aws_profile.py
"""

import re
import subprocess
import sys
from getpass import getpass

PROFILE = "sumika-profile"


def ask(prompt: str, pattern: str, *, hidden: bool = False) -> str:
    read = input
    if hidden:
        read = getpass
    value = read(prompt).strip()
    if not re.fullmatch(pattern, value):
        sys.exit("形が正しくないので、何も書き込みませんでした。")
    return value


def main() -> None:
    access_key = ask("アクセスキー（AKIA で始まる）: ", r"AKIA[A-Z0-9]{16}")
    secret_key = ask(
        "シークレットアクセスキー（画面には出ません）: ", r"[A-Za-z0-9/+=]{40}", hidden=True
    )
    region = ask("リージョン（例: ap-northeast-1）: ", r"[a-z]{2}(-[a-z]+)+-\d")

    # 引数で渡すとほかのプロセスから見えるので、標準入力で渡す。最後の空行は出力形式（変えない）
    subprocess.run(
        ["aws", "configure", "--profile", PROFILE],
        input=f"{access_key}\n{secret_key}\n{region}\n\n",
        text=True,
        stdout=subprocess.DEVNULL,
        check=True,
    )
    print(f"{PROFILE} を保存しました。つながるかを確かめます。")

    check = subprocess.run(["aws", "sts", "get-caller-identity", "--profile", PROFILE])
    if check.returncode != 0:
        sys.exit("AWS につながりませんでした。キーを確かめて、もう一度実行してください。")


if __name__ == "__main__":
    main()
