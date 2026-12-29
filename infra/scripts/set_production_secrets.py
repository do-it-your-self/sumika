"""本番の API が使うシークレットを、AWS の Parameter Store に入れる。

infra/production を apply したあとに動かす。
Claude と OpenAI の API キーは聞き、S3 を読み書きするキーは作る。

使い方: uv run --no-project --with boto3 python infra/scripts/set_production_secrets.py
"""

import sys
from getpass import getpass

import boto3

PROFILE = "sumika-profile"
FOLDER = "/sumika/production/api"
FILES_USER = "sumika-production-files"


def main() -> None:
    session = boto3.Session(profile_name=PROFILE)
    parameters = session.client("ssm")
    iam = session.client("iam")

    # 片方だけを間違えても、何も書き込まないように、先に両方を聞く
    claude_key = ask_key("Claude", "sk-ant-")
    openai_key = ask_key("OpenAI", "sk-")
    if openai_key.startswith("sk-ant-"):
        sys.exit("OpenAI のキーの所に Claude のキーが貼られたので、何も書き込みませんでした。")
    if claude_key:
        save(parameters, "ANTHROPIC_API_KEY", claude_key)
    if openai_key:
        save(parameters, "OPENAI_API_KEY", openai_key)

    if iam.list_access_keys(UserName=FILES_USER)["AccessKeyMetadata"]:
        print(f"{FILES_USER} のキーはもうあるので、作りませんでした。")
        return
    created = iam.create_access_key(UserName=FILES_USER)["AccessKey"]
    save(parameters, "UPLOADS_ACCESS_KEY_ID", created["AccessKeyId"])
    save(parameters, "UPLOADS_SECRET_ACCESS_KEY", created["SecretAccessKey"])


def ask_key(service: str, prefix: str) -> str:
    """何も貼り付けなければ、空を返す。"""
    # getpass なので、貼り付けたキーは画面にもシェルの履歴にも残らない
    key = getpass(
        f"本番用の {service} API のキーを貼り付けて Enter"
        "（画面には出ません。変えないときは、そのまま Enter）: "
    ).strip()
    if not key:
        return key
    if not key.startswith(prefix) or not key.isascii() or not key.isprintable() or " " in key:
        sys.exit(f"{prefix} で始まるキーではないので、何も書き込みませんでした。")
    return key


def save(parameters, name: str, value: str) -> None:
    parameters.put_parameter(
        Name=f"{FOLDER}/{name}", Value=value, Type="SecureString", Overwrite=True
    )
    print(f"{name} を入れました。")


if __name__ == "__main__":
    main()
