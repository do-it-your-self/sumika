"""資料に添えたファイルの、一覧に並べる小さい絵。

元のファイルは大きいので、初めて見るときに 1 回だけ作り、元のファイルの隣に置いておく。
"""

from io import BytesIO

from app.document_reading.page_images import render_page
from app.property_documents.models import PropertyDocumentFile
from app.uploads.storage import LocalFolder, S3Bucket

# 一番長い辺の長さ（画素）。画素の細かい画面でも、ぼやけない大きさ
THUMBNAIL_SIDE = 480


def thumbnail_path(file: PropertyDocumentFile) -> str:
    return f"{file.path}-thumbnail"


def read_thumbnail(storage: LocalFolder | S3Bucket, file: PropertyDocumentFile) -> bytes:
    path = thumbnail_path(file)
    if storage.exists(path):
        return storage.read(path)
    page = render_page(
        storage.read(file.path), file.content_type, page_number=1, longest_side=THUMBNAIL_SIDE
    )
    storage.save(path, BytesIO(page.jpeg), "image/jpeg")
    # 作っている間に元のファイルが消されたら、小さい絵だけを残さない
    if not storage.exists(file.path):
        storage.delete(path)
    return page.jpeg
