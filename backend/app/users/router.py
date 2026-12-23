from fastapi import APIRouter

from app.errors import UNAUTHORIZED
from app.users.current_user import CurrentUser
from app.users.schemas import UserDetail

router = APIRouter()


@router.get("/users/me", operation_id="getCurrentUser", responses=UNAUTHORIZED)
def get_current_user(user: CurrentUser) -> UserDetail:
    """ログイン中の自分。"""
    return UserDetail.model_validate(user)
