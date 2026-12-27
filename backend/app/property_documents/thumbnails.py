"""アップロードされたファイルの、一覧に並べる小さい絵。

元のファイルは大きいので、初めて見るときに 1 回だけ作り、元のファイルの隣に置いておく。
"""

from io import BytesIO

from app.document_reading.page_images import render_page
from app.uploads.storage import LocalFolder, S3Bucket

# 一番長い辺の長さ（画素）。画素の細かい画面でも、ぼやけない大きさ
THUMBNAIL_SIDE = 480


def thumbnail_path(path: str) -> str:
    return f"{path}-thumbnail"


def read_thumbnail(
    storage: LocalFolder | S3Bucket,
    original_path: str,
    content_type: str,
    longest_side: int = THUMBNAIL_SIDE,
) -> bytes:
    path = thumbnail_path(original_path)
    if storage.exists(path):
        return storage.read(path)
    page = render_page(
        storage.read(original_path), content_type, page_number=1, longest_side=longest_side
    )
    storage.save(path, BytesIO(page.jpeg), "image/jpeg")
    # 作っている間に元のファイルが消されたら、小さい絵だけを残さない
    if not storage.exists(original_path):
        storage.delete(path)
    return page.jpeg
