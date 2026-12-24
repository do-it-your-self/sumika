from fastapi import APIRouter

from app.companies.current_company import CurrentCompany
from app.companies.schemas import CompanyDetail
from app.errors import FORBIDDEN, UNAUTHORIZED

router = APIRouter()


@router.get("/companies/me", operation_id="getCurrentCompany", responses=UNAUTHORIZED | FORBIDDEN)
def get_current_company(company: CurrentCompany) -> CompanyDetail:
    """ログイン中の会社。"""
    return CompanyDetail.model_validate(company)
