"""本番の API が使うシークレットを、AWS の Parameter Store に入れる。

infra/production を apply したあとに動かす。Claude の API キーは聞き、S3 を読み書きするキーは作る。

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

    # getpass なので、貼り付けたキーは画面にもシェルの履歴にも残らない
    key = getpass("本番用の Claude API のキーを貼り付けて Enter（画面には出ません）: ").strip()
    if not key.startswith("sk-ant-") or not key.isascii() or not key.isprintable() or " " in key:
        sys.exit("sk-ant- で始まるキーではないので、何も書き込みませんでした。")
    save(parameters, "ANTHROPIC_API_KEY", key)

    if iam.list_access_keys(UserName=FILES_USER)["AccessKeyMetadata"]:
        print(f"{FILES_USER} のキーはもうあるので、作りませんでした。")
        return
    created = iam.create_access_key(UserName=FILES_USER)["AccessKey"]
    save(parameters, "UPLOADS_ACCESS_KEY_ID", created["AccessKeyId"])
    save(parameters, "UPLOADS_SECRET_ACCESS_KEY", created["SecretAccessKey"])


def save(parameters, name: str, value: str) -> None:
    parameters.put_parameter(
        Name=f"{FOLDER}/{name}", Value=value, Type="SecureString", Overwrite=True
    )
    print(f"{name} を入れました。")


if __name__ == "__main__":
    main()
