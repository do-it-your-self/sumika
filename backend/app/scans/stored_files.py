"""スキャンのファイルを、保存先から取り出す。

DB には、保存先によらないパス（scans/ から始まる）だけがある。どこから読むかは、設定で決まる。
"""

import mimetypes
from functools import lru_cache
from typing import Annotated

from botocore.exceptions import ClientError
from fastapi import Depends, HTTPException, Response
from fastapi.responses import FileResponse

from app.scans.models import FileRef
from app.settings import settings
from app.uploads.storage import LOCAL_FOLDER, LocalFolder, S3Bucket, get_s3_client


@lru_cache
def get_scan_storage() -> LocalFolder | S3Bucket:
    if settings.scan_data_folder is not None:
        return LocalFolder(settings.scan_data_folder)
    if not settings.uploads_bucket:
        return LocalFolder(LOCAL_FOLDER)
    return S3Bucket(get_s3_client(), settings.uploads_bucket)


ScanStorage = Annotated[LocalFolder | S3Bucket, Depends(get_scan_storage)]


def read_scan_file(storage: LocalFolder | S3Bucket, file: FileRef) -> bytes:
    try:
        return storage.read(file.path)
    except FileNotFoundError as error:
        raise _missing(file) from error
    except ClientError as error:
        if error.response["Error"]["Code"] == "NoSuchKey":
            raise _missing(file) from error
        raise


def respond_with_scan_file(storage: LocalFolder | S3Bucket, file: FileRef) -> Response:
    # 見てよい人かを、開くたびに確かめる。ブラウザーに残すと、ログアウトしたあとにも見えてしまう
    headers = {"Cache-Control": "no-store"}
    media_type = mimetypes.guess_type(file.path)[0] or "application/octet-stream"
    if isinstance(storage, S3Bucket):
        return Response(read_scan_file(storage, file), media_type=media_type, headers=headers)
    if not storage.exists(file.path):
        raise _missing(file)
    return FileResponse(storage.locate(file.path), media_type=media_type, headers=headers)


def find_scan_file_url(storage: LocalFolder | S3Bucket, file: FileRef) -> str | None:
    """画面が S3 から直接読むための URL。この PC のフォルダーにあるときは None。"""
    if isinstance(storage, S3Bucket):
        return storage.make_url(file.path)
    return None


def _missing(file: FileRef) -> HTTPException:
    return HTTPException(404, f"{file.path.rsplit('/', 1)[-1]} が保存先にありません")
