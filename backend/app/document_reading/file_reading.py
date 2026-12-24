"""資料のファイルのうち、まだ文章にしていないページを読む。"""

import asyncio
import logging
from collections.abc import Callable
from functools import cache
from typing import Annotated

from anthropic import AsyncAnthropic
from fastapi import Depends
from sqlalchemy.orm import Session

from app.database import SessionOpener
from app.document_reading.page_images import UnreadableFileError, count_pages, render_page
from app.document_reading.page_reader import read_page
from app.property_documents.models import PropertyDocumentFile, PropertyDocumentPage
from app.settings import settings
from app.uploads.storage import LocalFolder, S3Bucket, UploadStorage

logger = logging.getLogger(__name__)

# 1 つのファイルで、同時に AI に読ませるページの数
PAGES_AT_ONCE = 4
# 混んでいるときに、SDK が間を空けて送り直す回数
MAX_RETRIES = 5


@cache
def get_reading_client() -> AsyncAnthropic | None:
    """キーが無くても、ファイルは添えられる。文章にはしない。"""
    api_key = settings.anthropic_api_key.get_secret_value()
    if not api_key:
        return None
    return AsyncAnthropic(api_key=api_key, max_retries=MAX_RETRIES)


class FileReader:
    def __init__(
        self,
        client: Annotated[AsyncAnthropic | None, Depends(get_reading_client)],
        storage: UploadStorage,
        open_session: SessionOpener,
    ) -> None:
        self._client = client
        self._storage: LocalFolder | S3Bucket = storage
        self._open_session: Callable[[], Session] = open_session

    async def read(self, file_id: int) -> None:
        """読めたページから順に残す。途中で止まっても、もう一度呼べば、残りだけを読む。"""
        if self._client is None:
            logger.warning("API キーが無いので、ファイル %s を文章にしません", file_id)
            return
        try:
            opened = await asyncio.to_thread(self._open, file_id)
            if opened is None:
                return
            content, content_type, unread = opened
            turn = asyncio.Semaphore(PAGES_AT_ONCE)
            readings = [self._read_page(turn, content, content_type, n) for n in unread]
            # 読めたものから、1 ページずつ残す
            for reading in asyncio.as_completed(readings):
                page_number, text = await reading
                if text is not None:
                    await asyncio.to_thread(self._save, file_id, page_number, text)
        except UnreadableFileError:
            logger.exception("ファイル %s は、開けないので文章にできません", file_id)

    def _open(self, file_id: int) -> tuple[bytes, str, list[int]] | None:
        with self._open_session() as session:
            file = session.get(PropertyDocumentFile, file_id)
            # ブランチの DB には、ほかの置き場所のファイルを指す行もある
            if file is None or file.storage_root.location != self._storage.location:
                return None
            read = {page.page_number for page in file.pages}
            path, content_type = file.path, file.content_type
        content = self._storage.read(path)
        pages = range(1, count_pages(content, content_type) + 1)
        return content, content_type, [number for number in pages if number not in read]

    async def _read_page(
        self,
        turn: asyncio.Semaphore,
        content: bytes,
        content_type: str,
        page_number: int,
    ) -> tuple[int, str | None]:
        async with turn:
            try:
                image = await asyncio.to_thread(render_page, content, content_type, page_number)
            except UnreadableFileError:
                logger.exception("%s ページ目は、開けないので文章にできません", page_number)
                return page_number, None
            return page_number, await read_page(self._client, image)

    def _save(self, file_id: int, page_number: int, text: str) -> None:
        with self._open_session() as session:
            # 読んでいる間に、ファイルが消されていることがある
            file = session.get(PropertyDocumentFile, file_id, with_for_update=True)
            if file is not None:
                session.add(
                    PropertyDocumentPage(file_id=file_id, page_number=page_number, text=text)
                )
                session.commit()
