"""アップロードされたファイルを置くパス。S3 のキーと、DB に入れるパスは同じ。

物件ごと、資料ごとにまとめて一覧したり消したりできるように、ID で分ける。
name は、元のファイル名ではなく、ほかと重ならない名前。
"""


def document_file_path(property_id: int, document_id: int, name: str) -> str:
    return f"documents/{property_id}/{document_id}/{name}"


def property_image_path(property_id: int, name: str) -> str:
    return f"documents/{property_id}/images/{name}"


def memo_thumbnail_path(property_id: int, name: str) -> str:
    return f"documents/{property_id}/memos/{name}"
