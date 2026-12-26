from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, UploadFile
from sqlalchemy import select

from app.authentication.access_token import AccessTokenClaims
from app.companies.models import Company
from app.database import DatabaseSession
from app.errors import FORBIDDEN, NOT_FOUND, UNAUTHORIZED, ErrorMessage
from app.properties.models import Property, PropertyThumbnail
from app.property_documents.ownership import OwnProperty
from app.property_thumbnails.saving import (
    MAX_IMAGE_BYTES,
    THUMBNAIL_TYPE,
    remove_thumbnail,
    replace_thumbnail,
)
from app.uploads.storage import UploadStorage
from app.viewing.viewable_properties import is_viewable_by

# 物件を見てよい人が、サムネイルを見るためのもの
viewing_router = APIRouter(responses=UNAUTHORIZED | NOT_FOUND)
# 不動産会社が、自分の物件のサムネイルを選ぶためのもの
company_router = APIRouter(
    prefix="/companies/me/properties/{property_id}/thumbnail",
    responses=UNAUTHORIZED | FORBIDDEN | NOT_FOUND,
)


def find_viewable_thumbnail(
    thumbnail_id: int, claims: AccessTokenClaims, session: DatabaseSession
) -> PropertyThumbnail:
    found = session.scalar(
        select(PropertyThumbnail)
        .join(Property, PropertyThumbnail.property_id == Property.id)
        .join(Company, Property.company_id == Company.id)
        .where(PropertyThumbnail.id == thumbnail_id, is_viewable_by(claims))
    )
    if found is None:
        raise HTTPException(404, "サムネイルが見つかりません")
    return found


@viewing_router.get(
    "/property-thumbnails/{thumbnail_id}",
    operation_id="getPropertyThumbnail",
    response_class=Response,
    responses={
        200: {"content": {THUMBNAIL_TYPE: {"schema": {"type": "string", "format": "binary"}}}}
    },
)
def get_property_thumbnail(
    thumbnail: Annotated[PropertyThumbnail, Depends(find_viewable_thumbnail)],
    storage: UploadStorage,
) -> Response:
    """物件のサムネイル。公開していない物件のものは、持ち主の会社だけが見られる。"""
    if thumbnail.root != storage.location:
        raise HTTPException(404, "サムネイルが、今の保存先にありません")
    return Response(
        storage.read(thumbnail.path),
        media_type=THUMBNAIL_TYPE,
        # ブラウザーに残すと、ログアウトしたあとにも見えてしまう
        headers={"Cache-Control": "no-store"},
    )


@company_router.put(
    "",
    operation_id="replacePropertyThumbnail",
    status_code=204,
    # ログインを確かめる前に本文を受け取るので、ログインしていない人が送れる大きさも、これで決まる。
    # 名前などの分だけ、画像の上限より大きくする
    max_body_size=MAX_IMAGE_BYTES + 100_000,
    responses={
        413: {"model": ErrorMessage, "description": "画像が大きすぎる"},
        415: {"model": ErrorMessage, "description": "画像ではないか、壊れている"},
    },
)
def replace_property_thumbnail(
    file: UploadFile, own_property: OwnProperty, session: DatabaseSession, storage: UploadStorage
) -> None:
    """サムネイルを選ぶ。もうあれば、差し替える。"""
    replace_thumbnail(session, storage, own_property, file)


@company_router.delete("", operation_id="removePropertyThumbnail", status_code=204)
def remove_property_thumbnail(
    own_property: OwnProperty, session: DatabaseSession, storage: UploadStorage
) -> None:
    remove_thumbnail(session, storage, own_property)
