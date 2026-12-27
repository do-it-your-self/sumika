from fastapi import APIRouter

from app.companies.current_company import CurrentCompany
from app.database import DatabaseSession
from app.errors import FORBIDDEN, UNAUTHORIZED, ErrorMessage
from app.property_categories.company_categories import create_category, find_categories
from app.property_categories.schemas import CategoryDetail, NewCategory

# 不動産会社が、自分のカテゴリーを扱うためのもの。物件に付けるのは、物件の情報の保存で行う
router = APIRouter(prefix="/companies/me/categories", responses=UNAUTHORIZED | FORBIDDEN)


@router.get("", operation_id="listCategories")
def list_categories(company: CurrentCompany, session: DatabaseSession) -> list[CategoryDetail]:
    """ログイン中の会社のカテゴリーを、作った順に返す。"""
    return [CategoryDetail.model_validate(row) for row in find_categories(session, company)]


@router.post(
    "",
    operation_id="createCategory",
    status_code=201,
    responses={409: {"model": ErrorMessage, "description": "同じ名前のカテゴリーがある"}},
)
def create_company_category(
    new: NewCategory, company: CurrentCompany, session: DatabaseSession
) -> CategoryDetail:
    """ログイン中の会社のカテゴリーを作る。"""
    return CategoryDetail.model_validate(create_category(session, company, new.name))
