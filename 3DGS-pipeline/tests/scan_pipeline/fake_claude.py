import json

import httpx2

# anthropic.Anthropic をこの見本に差し替えるテストでも、本物を作れるように名前で持つ
from anthropic import Anthropic, DefaultHttpxClient


class FakeClaude:
    """送られた中身を覚えて、決めておいた答えを返す。外へは何も送らない。"""

    def __init__(self, text: str = '{"keep": true, "reason": "写真に窓が写っている"}'):
        self.text = text
        self.stop_reason = "end_turn"
        self.status = 200
        self.error: Exception | None = None
        """答えの途中で起きる失敗。"""
        self.body: bytes | None = None
        """答えの代わりに返す中身。"""
        self.requests: list[dict] = []

    def create_client(self) -> Anthropic:
        http_client = DefaultHttpxClient(transport=httpx2.MockTransport(self._respond))
        return Anthropic(api_key="test", max_retries=0, http_client=http_client)

    def _respond(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(json.loads(request.content))
        if self.status != 200:
            return httpx2.Response(self.status, json={"type": "error", "error": {}})
        if self.body is not None:
            return httpx2.Response(200, content=self.body)
        headers = {"content-type": "text/event-stream", "request-id": "req_1"}
        return httpx2.Response(200, headers=headers, content=self._stream())

    def _stream(self):
        message = {"id": "msg_1", "type": "message", "role": "assistant", "content": []}
        message |= {"model": "some-model-1", "stop_reason": None, "stop_sequence": None}
        message |= {"usage": {"input_tokens": 1200, "output_tokens": 1}}
        yield _event("message_start", message=message)
        # 答えの前に、考えた分が中身を伏せて届く
        thinking = {"type": "thinking", "thinking": "", "signature": "x"}
        yield _event("content_block_start", index=0, content_block=thinking)
        yield _event("content_block_stop", index=0)
        yield _event("content_block_start", index=1, content_block={"type": "text", "text": ""})
        if self.error is not None:
            raise self.error
        delta = {"type": "text_delta", "text": self.text}
        yield _event("content_block_delta", index=1, delta=delta)
        yield _event("content_block_stop", index=1)
        stop = {"stop_reason": self.stop_reason, "stop_sequence": None}
        yield _event("message_delta", delta=stop, usage={"output_tokens": 300})
        yield _event("message_stop")


def _event(name: str, **values) -> bytes:
    return f"event: {name}\ndata: {json.dumps({'type': name, **values})}\n\n".encode()
