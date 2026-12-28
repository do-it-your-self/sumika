"""Cognito が出したアクセストークンを確かめる。"""

from typing import Annotated, Any

import jwt
from fastapi import Depends, HTTPException, Request
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from jwt.exceptions import InvalidTokenError, PyJWKClientConnectionError, PyJWKClientError

from app.authentication.development_login import find_development_claims
from app.database import DatabaseSession
from app.settings import settings

# ユーザープールの ID は、「リージョン_文字列」の形をしている
REGION = settings.cognito_user_pool_id.split("_")[0]
ISSUER = f"https://cognito-idp.{REGION}.amazonaws.com/{settings.cognito_user_pool_id}"

# 署名を確かめる公開鍵。Cognito から取ったものを、しばらく使い回す。
# 応答を待つ間はほかのリクエストも止まりやすいので、タイムアウトを既定の 30 秒より短くする
public_keys = jwt.PyJWKClient(f"{ISSUER}/.well-known/jwks.json", timeout=5)


class LoginRequired(HTTPException):
    def __init__(self) -> None:
        super().__init__(401, "ログインし直してください", headers={"WWW-Authenticate": "Bearer"})


# リクエストの Authorization ヘッダー。無ければ None
BearerCredentials = Annotated[
    HTTPAuthorizationCredentials | None, Depends(HTTPBearer(auto_error=False))
]


def verify_access_token(
    credentials: BearerCredentials, request: Request, session: DatabaseSession
) -> dict[str, Any]:
    """トークンの署名、発行元、期限、種類、クライアントを確かめて、中身を返す。"""
    if credentials is None:
        raise LoginRequired
    token = credentials.credentials
    client_host = request.client.host if request.client else None
    development_claims = find_development_claims(token, client_host, session)
    if development_claims is not None:
        return development_claims

    if not (settings.cognito_user_pool_id and settings.cognito_web_client_id):
        # 設定が足りないのはサーバー側の問題で、ログインし直しても直らない
        raise RuntimeError(
            "backend/cognito.env に、COGNITO_USER_POOL_ID と COGNITO_WEB_CLIENT_ID を書いてください"
        )

    try:
        claims = jwt.decode(
            token,
            public_keys.get_signing_key_from_jwt(token),
            algorithms=["RS256"],
            issuer=ISSUER,
            # 発行の時刻は見ない。サーバーの時計が少し遅れるだけで、出たばかりのトークンを断るため
            options={"require": ["exp", "sub"], "verify_iat": False},
        )
    except PyJWKClientConnectionError:
        # 公開鍵を取れないのはサーバー側の問題で、ログインし直しても直らない
        raise
    except (InvalidTokenError, PyJWKClientError) as error:
        raise LoginRequired from error

    # アクセストークンには aud が無く、どのクライアントから出たかは client_id に入っている
    if claims.get("token_use") != "access":
        raise LoginRequired
    if claims.get("client_id") != settings.cognito_web_client_id:
        raise LoginRequired
    return claims


# ログイン中の人のトークンの中身。ログインしていなければ 401 を返す
AccessTokenClaims = Annotated[dict[str, Any], Depends(verify_access_token)]
