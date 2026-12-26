from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from sqlalchemy import select

from app.authentication.access_token import AccessTokenClaims
from app.companies.current_company import CurrentCompany
from app.companies.models import Company
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.properties.models import Property, PropertyImage
from app.property_documents.ownership import OwnProperty
from app.property_documents.thumbnails import read_thumbnail
from app.property_images.attachments import IMAGE_TYPE, MAX_IMAGE_BYTES, add_image, delete_image
from app.uploads.storage import UploadStorage
from app.viewing.viewable_properties import is_viewable_by

IMAGE_RESPONSES: dict[int | str, dict[str, Any]] = {
    200: {"content": {IMAGE_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
}
# 一番長い辺の長さ（画素）。縦長の画像を、横に長いカードいっぱいに広げても、ぼやけない大きさ
THUMBNAIL_SIDE = 1280

# 物件を見てよい人が、画像を見るためのもの
viewing_router = APIRouter(prefix="/property-images", responses=UNAUTHORIZED | NOT_FOUND)
# 不動産会社が、自分の物件の画像を足したり消したりするためのもの
company_router = APIRouter(prefix="/companies/me", responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND)


def find_viewable_image(
    image_id: int, claims: AccessTokenClaims, session: DatabaseSession, storage: UploadStorage
) -> PropertyImage:
    """公開していない物件の画像は、持ち主の会社だけが見られる。"""
    found = session.scalar(
        select(PropertyImage)
        .join(Property, PropertyImage.property_id == Property.id)
        .join(Company, Property.company_id == Company.id)
        .where(PropertyImage.id == image_id, is_viewable_by(claims))
    )
    if found is None:
        raise HTTPException(404, "画像が見つかりません")
    if found.root != storage.location:
        raise HTTPException(404, "画像が、今の保存先にありません")
    return found


def find_own_image(
    image_id: int, company: CurrentCompany, session: DatabaseSession
) -> PropertyImage:
    found = session.scalar(
        select(PropertyImage)
        .join(Property, PropertyImage.property_id == Property.id)
        .where(PropertyImage.id == image_id, Property.company_id == company.id)
    )
    if found is None:
        raise HTTPException(404, "画像が見つかりません")
    return found


ViewableImage = Annotated[PropertyImage, Depends(find_viewable_image)]


@viewing_router.get(
    "/{image_id}",
    operation_id="getPropertyImage",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_property_image(image: ViewableImage, storage: UploadStorage) -> Response:
    """物件の画像。画面いっぱいに出すためのもの。"""
    return _respond(storage.read(image.path))


@viewing_router.get(
    "/{image_id}/thumbnail",
    operation_id="getPropertyImageThumbnail",
    response_class=Response,
    responses=IMAGE_RESPONSES,
)
def get_property_image_thumbnail(image: ViewableImage, storage: UploadStorage) -> Response:
    """一覧に並べる、小さい画像。"""
    return _respond(read_thumbnail(storage, image.path, IMAGE_TYPE, THUMBNAIL_SIDE))


@company_router.post(
    "/properties/{property_id}/images",
    operation_id="addPropertyImage",
    status_code=204,
    # ログインを確かめる前に本文を受け取るので、ログインしていない人が送れる大きさも、これで決まる。
    # 名前などの分だけ、画像の上限より大きくする
    max_body_size=MAX_IMAGE_BYTES + 100_000,
    responses={
        409: {"model": ErrorMessage, "description": "画像の数が上限に届いている"},
        413: {"model": ErrorMessage, "description": "画像が大きすぎる"},
        415: {"model": ErrorMessage, "description": "画像ではないか、壊れている"},
    },
)
def add_property_image(
    file: UploadFile, own_property: OwnProperty, session: DatabaseSession, storage: UploadStorage
) -> None:
    """物件の画像を、最後に 1 枚足す。"""
    add_image(session, storage, own_property, file)


@company_router.delete(
    "/property-images/{image_id}", operation_id="deletePropertyImage", status_code=204
)
def delete_property_image(
    image: Annotated[PropertyImage, Depends(find_own_image)],
    session: DatabaseSession,
    storage: UploadStorage,
) -> None:
    delete_image(session, storage, image)


def _respond(jpeg: bytes) -> Response:
    # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
    return Response(jpeg, media_type=IMAGE_TYPE, headers={"Cache-Control": "no-store"})
