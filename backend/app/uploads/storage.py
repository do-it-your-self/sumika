"""ファイルの中身を置く所。

バケットの中は、documents/（資料、物件の画像、メモの画像）と scans/（スキャン）に分ける。
"""

import shutil
import time
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from fastapi import Depends

from app.settings import settings

# 物件の資料などを置く所。DB のパスには付けない
DOCUMENTS_PREFIX = "documents/"
# この間は、同じファイルに同じ URL を返す（秒）。
# URL が変わると、ブラウザーは前に受け取った中身を使えない
SAME_URL_SECONDS = 15 * 60
# URL を使える長さ（秒）。切り替わる直前に渡した URL でも、半分は残る
URL_LIFETIME_SECONDS = 2 * SAME_URL_SECONDS

# 開発サーバーがそのまま渡す data/ とは分ける。公開していない物件の資料も入るため
LOCAL_FOLDER = Path(__file__).resolve().parents[3] / "uploads"


class LocalFolder:
    """この PC のフォルダー。S3 のバケットを作っていなくても、開発できるようにする。"""

    kind = "local"

    def __init__(self, folder: Path) -> None:
        self._folder = folder
        self.location = folder.as_posix()

    def save(self, path: str, content: BinaryIO, content_type: str) -> None:
        target = self._folder / path
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("wb") as file:
            shutil.copyfileobj(content, file)

    def locate(self, path: str) -> Path:
        return self._folder / path

    def read(self, path: str) -> bytes:
        return (self._folder / path).read_bytes()

    def exists(self, path: str) -> bool:
        return (self._folder / path).is_file()

    def delete(self, path: str) -> None:
        (self._folder / path).unlink(missing_ok=True)


class S3Bucket:
    """S3 のバケット。"""

    kind = "s3"

    def __init__(self, client: Any, bucket: str) -> None:
        self._client = client
        self._bucket = bucket
        self.location = f"s3://{bucket}"

    def save(self, path: str, content: BinaryIO, content_type: str) -> None:
        self._client.upload_fileobj(
            content, self._bucket, path, ExtraArgs={"ContentType": content_type}
        )

    def read(self, path: str) -> bytes:
        return self._client.get_object(Bucket=self._bucket, Key=path)["Body"].read()

    def exists(self, path: str) -> bool:
        try:
            self._client.head_object(Bucket=self._bucket, Key=path)
        except ClientError as error:
            if error.response["Error"]["Code"] == "404":
                return False
            raise
        return True

    def delete(self, path: str) -> None:
        self._client.delete_object(Bucket=self._bucket, Key=path)

    def make_url(self, path: str) -> str:
        """ログインなしで、少しの間だけ中身を読める URL。見てよい人かは、呼ぶ側が先に確かめる。"""
        return _sign_url(self._client, self._bucket, path, int(time.time() // SAME_URL_SECONDS))


@lru_cache
def _sign_url(client: Any, bucket: str, path: str, _period: int) -> str:
    """署名には時刻が入り、作るたびに変わる。_period が同じ間は、覚えておいた URL を返す。"""
    return client.generate_presigned_url(
        "get_object",
        Params={
            "Bucket": bucket,
            "Key": path,
            "ResponseCacheControl": f"private, max-age={SAME_URL_SECONDS}",
        },
        ExpiresIn=URL_LIFETIME_SECONDS,
    )


class DocumentsInBucket(S3Bucket):
    """バケットの documents/ の下。

    前は、バケットの直下に置いていた。documents/ に移す前のファイルも、読んだり消したりできる。
    """

    def save(self, path: str, content: BinaryIO, content_type: str) -> None:
        super().save(DOCUMENTS_PREFIX + path, content, content_type)

    def read(self, path: str) -> bytes:
        try:
            return super().read(DOCUMENTS_PREFIX + path)
        except self._client.exceptions.NoSuchKey:
            return super().read(path)

    def exists(self, path: str) -> bool:
        return super().exists(DOCUMENTS_PREFIX + path) or super().exists(path)

    def delete(self, path: str) -> None:
        super().delete(DOCUMENTS_PREFIX + path)
        # 直下に残すと、あとから documents/ に移したときに、消したものが戻る
        super().delete(path)


@lru_cache
def get_upload_storage() -> LocalFolder | S3Bucket:
    if not settings.uploads_bucket:
        return LocalFolder(LOCAL_FOLDER)
    return DocumentsInBucket(get_s3_client(), settings.uploads_bucket)


@lru_cache
def get_s3_client() -> Any:
    session = boto3.Session(
        aws_access_key_id=settings.uploads_access_key_id or None,
        aws_secret_access_key=settings.uploads_secret_access_key.get_secret_value() or None,
        region_name=settings.uploads_region or None,
    )
    # つながらないときに、画面を何分も待たせない
    config = Config(
        connect_timeout=5,
        read_timeout=30,
        retries={"mode": "standard"},
        # 指定しないと、URL の署名が古い方式になる
        signature_version="s3v4",
        # 画面に渡す URL を、リージョンの入ったアドレスにする
        s3={"addressing_style": "virtual"},
    )
    return session.client("s3", config=config)


# 新しいファイルを置く所
UploadStorage = Annotated[LocalFolder | S3Bucket, Depends(get_upload_storage)]
