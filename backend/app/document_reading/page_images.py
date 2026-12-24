"""PDF と画像のファイルから、ページごとの画像を作る。画像のファイルは、1 ページと数える。"""

from dataclasses import dataclass
from io import BytesIO
from threading import Lock

import pypdfium2 as pdfium
from PIL import Image, ImageOps

PDF = "application/pdf"
# AI が縮めずに見られる、一番長い辺の長さ（画素）
LONGEST_SIDE = 2576
JPEG_QUALITY = 90

# PDF を読む部品は、同時に 2 つの所から使えない
_pdf_lock = Lock()


class UnreadableFileError(Exception):
    """壊れているか、パスワードが要るファイル。"""


@dataclass(frozen=True)
class PageImage:
    jpeg: bytes
    # PDF に文字として入っている文。画像では空
    printed_text: str = ""


def count_pages(content: bytes, content_type: str) -> int:
    if content_type != PDF:
        return 1
    try:
        with _pdf_lock, pdfium.PdfDocument(content) as document:
            return len(document)
    except pdfium.PdfiumError as error:
        raise UnreadableFileError from error


def render_page(content: bytes, content_type: str, page_number: int) -> PageImage:
    """page_number は、1 から始まる。"""
    try:
        if content_type == PDF:
            return _render_pdf_page(content, page_number)
        with Image.open(BytesIO(content)) as image:
            # 撮ったときの向きに直す
            upright = ImageOps.exif_transpose(image)
            return PageImage(_encode(upright))
    except (pdfium.PdfiumError, OSError, Image.DecompressionBombError) as error:
        raise UnreadableFileError from error


def _render_pdf_page(content: bytes, page_number: int) -> PageImage:
    with _pdf_lock, pdfium.PdfDocument(content) as document:
        page = document[page_number - 1]
        image = page.render(scale=LONGEST_SIDE / max(page.get_size())).to_pil()
        text = page.get_textpage().get_text_bounded()
        # 文字の対応表が壊れた PDF からは、送れない文字が出てくる
        printed_text = text.encode(errors="ignore").decode().replace("\0", "")
        return PageImage(_encode(image), printed_text)


def _encode(image: Image.Image) -> bytes:
    image.thumbnail((LONGEST_SIDE, LONGEST_SIDE))
    # 透けている所は、黒ではなく白にする
    page = Image.new("RGB", image.size, "white")
    visible = image.convert("RGBA")
    page.paste(visible, mask=visible)
    encoded = BytesIO()
    page.save(encoded, "JPEG", quality=JPEG_QUALITY)
    return encoded.getvalue()
