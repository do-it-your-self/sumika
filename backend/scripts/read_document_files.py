"""資料に添えたファイルのうち、まだ文章にしていないページを、AI に読ませる。

ファイルを添えたときに自動で読むので、ふだんは要らない。前からあるファイルと、途中で失敗したものに使う。

使い方（backend で）: uv run python scripts/read_document_files.py
"""

import asyncio
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select  # noqa: E402

from app.database import open_session  # noqa: E402
from app.document_reading.file_reading import FileReader, get_reading_client  # noqa: E402
from app.property_documents.models import PropertyDocumentFile  # noqa: E402
from app.uploads.storage import get_upload_storage  # noqa: E402


async def main() -> None:
    client = get_reading_client()
    if client is None:
        sys.exit("ANTHROPIC_API_KEY が設定されていません。")
    with open_session() as session:
        file_ids = session.scalars(
            select(PropertyDocumentFile.id).order_by(PropertyDocumentFile.id)
        ).all()
    reader = FileReader(client, get_upload_storage(), open_session)
    for done, file_id in enumerate(file_ids, 1):
        await reader.read(file_id)
        print(f"{done} / {len(file_ids)} 件")


if __name__ == "__main__":
    logging.basicConfig(level=logging.WARNING)
    asyncio.run(main())
