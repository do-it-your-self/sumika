"""ファイルの中身を置く所。"""

import shutil
from functools import lru_cache
from pathlib import Path
from typing import Annotated, Any, BinaryIO

import boto3
from botocore.config import Config
from botocore.exceptions import ClientError
from fastapi import Depends

from app.settings import settings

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


@lru_cache
def get_upload_storage() -> LocalFolder | S3Bucket:
    if not settings.uploads_bucket:
        return LocalFolder(LOCAL_FOLDER)
    session = boto3.Session(
        aws_access_key_id=settings.uploads_access_key_id or None,
        aws_secret_access_key=settings.uploads_secret_access_key.get_secret_value() or None,
        region_name=settings.uploads_region or None,
    )
    # つながらないときに、画面を何分も待たせない
    config = Config(connect_timeout=5, read_timeout=30, retries={"mode": "standard"})
    return S3Bucket(session.client("s3", config=config), settings.uploads_bucket)


# 新しいファイルを置く所
UploadStorage = Annotated[LocalFolder | S3Bucket, Depends(get_upload_storage)]
