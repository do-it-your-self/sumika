"""ログイン中の人が、一般ユーザーか不動産会社かを見分ける。"""

from typing import Annotated, Any

from fastapi import Depends, HTTPException

from app.authentication.access_token import AccessTokenClaims

# infra/cognito で作るグループの名前。管理者だけが、人を入れられる
COMPANY_GROUP = "company"


def require_general_user(claims: AccessTokenClaims) -> str:
    if _is_company(claims):
        raise HTTPException(403, "一般ユーザーだけが使えます")
    return claims["sub"]


def require_company(claims: AccessTokenClaims) -> str:
    if not _is_company(claims):
        raise HTTPException(
            403, "不動産会社だけが使えます。会社のアカウントでログインし直してください"
        )
    return claims["sub"]


def _is_company(claims: dict[str, Any]) -> bool:
    # どのグループにも入っていない人のトークンには、この項目が無い
    return COMPANY_GROUP in claims.get("cognito:groups", [])


# ログイン中の人の、Cognito のユーザー ID。ログインしていなければ 401、役が違えば 403 を返す
GeneralUserSub = Annotated[str, Depends(require_general_user)]
CompanySub = Annotated[str, Depends(require_company)]
