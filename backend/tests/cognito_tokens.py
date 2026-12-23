"""Cognito が出すアクセストークンと同じ形のものを、テスト用の鍵で作る。"""

import time
from typing import Any

import jwt
from cryptography.hazmat.primitives.asymmetric import rsa
from jwt.algorithms import RSAAlgorithm

KEY_ID = "test-key"
PRIVATE_KEY = rsa.generate_private_key(public_exponent=65537, key_size=2048)
PUBLIC_KEYS = {
    "keys": [
        RSAAlgorithm.to_jwk(PRIVATE_KEY.public_key(), as_dict=True)
        | {"kid": KEY_ID, "use": "sig", "alg": "RS256"}
    ]
}


def access_token_claims() -> dict[str, Any]:
    now = int(time.time())
    return {
        "sub": "person-1",
        "iss": "https://cognito-idp.ap-northeast-1.amazonaws.com/ap-northeast-1_TestPool",
        "client_id": "test-web-client",
        "token_use": "access",
        "scope": "aws.cognito.signin.user.admin",
        "username": "person-1",
        "auth_time": now,
        "iat": now,
        "exp": now + 3600,
    }


def sign(
    claims: dict[str, Any],
    key: rsa.RSAPrivateKey | str = PRIVATE_KEY,
    algorithm: str = "RS256",
    key_id: str = KEY_ID,
) -> str:
    return jwt.encode(claims, key, algorithm=algorithm, headers={"kid": key_id})


def login_as(cognito_sub: str, groups: list[str] | None = None) -> dict[str, str]:
    """その人としてログインしているときに、リクエストに付くヘッダー。"""
    claims = access_token_claims() | {"sub": cognito_sub}
    # Cognito は、どのグループにも入っていない人のトークンに、この項目を入れない
    if groups:
        claims["cognito:groups"] = groups
    return {"Authorization": f"Bearer {sign(claims)}"}
