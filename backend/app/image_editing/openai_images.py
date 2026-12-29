"""OpenAI の画像の編集の API に、画像と指示を送り、作った画像を受け取る。"""

import logging
from base64 import b64encode
from functools import cache

import httpx2
from fastapi import HTTPException

from app.image_editing.schemas import EditedImage, ImageEditFailure, ImageEditRequest
from app.settings import settings

logger = logging.getLogger(__name__)

OPENAI_URL = "https://api.openai.com/v1"
# つながるまでと、作り終わるまでに、待つ長さ（秒）
OPENAI_TIMEOUT = httpx2.Timeout(150, connect=5)

# 400 番台のうち、少し待つと、同じ指示で作れることがあるもの（時間切れと、混雑）
TEMPORARY_CLIENT_ERRORS = (408, 429)

FIXED_INSTRUCTION = """\
部屋の写真を、次の「指示」のとおりに変えてください。
指示された所のほかは、物の位置、形、色、明るさ、写す向きを変えないでください。"""
MARKUP_INSTRUCTION = """
重ねた黄色い線は、変える場所を示す目印です。線そのものは、画像に描かないでください。"""


@cache
def get_openai_client() -> httpx2.AsyncClient:
    api_key = settings.openai_api_key.get_secret_value()
    if not api_key:
        raise HTTPException(503, "画像を作る AI の API キーが設定されていません")
    return httpx2.AsyncClient(
        base_url=OPENAI_URL,
        headers={"Authorization": f"Bearer {api_key}"},
        timeout=OPENAI_TIMEOUT,
    )


async def edit_image(
    client: httpx2.AsyncClient, wanted: ImageEditRequest, size: tuple[int, int]
) -> EditedImage | ImageEditFailure:
    try:
        response = await client.post("/images/edits", json=_body_of(wanted, size))
    except httpx2.ReadTimeout:
        logger.exception("OpenAI の API が、時間内に画像を作り終わりませんでした")
        return ImageEditFailure(reason="timeout")
    except httpx2.HTTPError:
        logger.exception("OpenAI の API とやり取りできませんでした")
        return ImageEditFailure(reason="busy")
    if response.is_error:
        logger.error("OpenAI の API が %s を返しました：%s", response.status_code, response.text)
        return _failure_of(response)
    [created] = response.json()["data"]
    return EditedImage(picture=created["b64_json"])


def _body_of(wanted: ImageEditRequest, size: tuple[int, int]) -> dict[str, object]:
    # store は、JSON で送るときだけ指定できる
    width, height = size
    prompt = FIXED_INSTRUCTION
    body: dict[str, object] = {
        "model": settings.image_edit_model,
        "quality": settings.image_edit_quality,
        # 高くすると、指示していない所まで変わることがある
        "complexity": "low",
        "size": f"{width}x{height}",
        "output_format": "jpeg",
        "store": False,
        "images": [{"image_url": _data_url("image/jpeg", wanted.picture)}],
    }
    if wanted.markup is not None:
        prompt += MARKUP_INSTRUCTION
        body["markup"] = {"image_url": _data_url("image/png", wanted.markup)}
    body["prompt"] = f"{prompt}\n\n指示：{wanted.instruction}"
    return body


def _data_url(content_type: str, content: bytes) -> str:
    return f"data:{content_type};base64,{b64encode(content).decode()}"


def _failure_of(response: httpx2.Response) -> ImageEditFailure:
    error = _error_in(response)
    if error.get("type") == "image_generation_user_error":
        return ImageEditFailure(reason="refused")
    # 利用額の上限も 429 で届くが、待っても直らない
    if error.get("code") == "insufficient_quota":
        return ImageEditFailure(reason="unavailable")
    if response.is_server_error or response.status_code in TEMPORARY_CLIENT_ERRORS:
        return ImageEditFailure(reason="busy")
    return ImageEditFailure(reason="unavailable")


def _error_in(response: httpx2.Response) -> dict[str, object]:
    """途中のサーバーが返したエラーは、OpenAI の形ではないので、空にする。"""
    try:
        return dict(response.json()["error"])
    except (ValueError, KeyError, TypeError):
        return {}
