"""AI の API につなぐ。"""

from functools import cache

from anthropic import AsyncAnthropic, Timeout
from fastapi import HTTPException

from app.settings import settings

# つながるまでと、つながったあとに何も届かないときに、待つ長さ（秒）
AI_TIMEOUT = Timeout(60, connect=5)


@cache
def get_ai_client() -> AsyncAnthropic:
    api_key = settings.anthropic_api_key.get_secret_value()
    if not api_key:
        raise HTTPException(503, "AI の API キーが設定されていません")
    return AsyncAnthropic(api_key=api_key, timeout=AI_TIMEOUT)
