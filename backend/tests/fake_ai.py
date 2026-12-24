"""AI の API の代わり。決めておいた答えを、本物と同じ形で返す。"""

import json
from collections.abc import Callable, Iterable, Iterator
from typing import Any

import httpx2
from anthropic import AsyncAnthropic, DefaultAsyncHttpxClient

Event = dict[str, Any]


class FakeAi:
    def __init__(self) -> None:
        # 届いた質問。AI の API に送った JSON のまま
        self.requests: list[dict[str, Any]] = []
        self.respond: Callable[[], httpx2.Response]
        # 長い資料から探すときに、手がかりを聞かれた回。答えは、少しずつではなく 1 度に返す
        self.searches: list[dict[str, Any]] = []
        self.respond_to_search: Callable[[dict[str, Any]], httpx2.Response]

    def client(self) -> AsyncAnthropic:
        transport = httpx2.MockTransport(self._receive)
        return AsyncAnthropic(
            api_key="test-key",
            base_url="http://ai.test",
            max_retries=0,
            http_client=DefaultAsyncHttpxClient(transport=transport),
        )

    def will_answer(self, *blocks: list[Event], stop_reason: str = "end_turn") -> None:
        """blocks は、text_block で作る。"""
        self.will_send([*start_answer(), *number_blocks(blocks), *end_answer(stop_reason)])

    def will_send(self, events: Iterable[Event]) -> None:
        body = encode_events(events)
        self.respond = lambda: httpx2.Response(200, content=body)

    def will_fail(self, status: int, type: str) -> None:
        self.respond = lambda: httpx2.Response(status, json=error_event(type))

    def will_suggest(self, words: list[str], numbers: list[int]) -> None:
        """探す手がかりとして、言い換えの言葉と、節の番号を返す。"""

        def respond(request: dict[str, Any]) -> httpx2.Response:
            [wanted] = request["output_config"]["format"]["schema"]["properties"]
            reply = {wanted: {"words": words, "numbers": numbers}[wanted]}
            [start] = start_answer()
            content = [{"type": "text", "text": json.dumps(reply)}]
            message = {**start["message"], "content": content, "stop_reason": "end_turn"}
            return httpx2.Response(200, json=message)

        self.respond_to_search = respond

    def _receive(self, request: httpx2.Request) -> httpx2.Response:
        body = json.loads(request.content)
        if not body.get("stream"):
            self.searches.append(body)
            return self.respond_to_search(body)
        self.requests.append(body)
        return self.respond()


def text_block(*pieces: str, citations: Iterable[dict[str, Any]] = ()) -> list[Event]:
    """1 つのブロック。文は pieces に分かれて届き、引用した場所は、そのあとに届く。"""
    deltas = [{"type": "text_delta", "text": piece} for piece in pieces]
    deltas += [{"type": "citations_delta", "citation": citation} for citation in citations]
    return [
        {"type": "content_block_start", "content_block": {"type": "text", "text": ""}},
        *[{"type": "content_block_delta", "delta": delta} for delta in deltas],
        {"type": "content_block_stop"},
    ]


def cite_document(document_index: int) -> dict[str, Any]:
    return {
        "type": "char_location",
        "cited_text": "",
        "document_index": document_index,
        "document_title": None,
        "start_char_index": 0,
        "end_char_index": 1,
    }


def cite_measurements(document_index: int, start: int, end: int) -> dict[str, Any]:
    return {
        "type": "content_block_location",
        "cited_text": "",
        "document_index": document_index,
        "document_title": None,
        "start_block_index": start,
        "end_block_index": end,
    }


def start_answer() -> list[Event]:
    message = {
        "id": "msg_test",
        "type": "message",
        "role": "assistant",
        "model": "test-model",
        "content": [],
        "stop_reason": None,
        "stop_sequence": None,
        "usage": {"input_tokens": 1, "output_tokens": 1},
    }
    return [{"type": "message_start", "message": message}]


def number_blocks(blocks: Iterable[list[Event]]) -> Iterator[Event]:
    for index, block in enumerate(blocks):
        for event in block:
            yield {**event, "index": index}


def end_answer(stop_reason: str = "end_turn") -> list[Event]:
    delta = {"stop_reason": stop_reason, "stop_sequence": None}
    return [
        {"type": "message_delta", "delta": delta, "usage": {"output_tokens": 1}},
        {"type": "message_stop"},
    ]


def error_event(type: str) -> Event:
    return {"type": "error", "error": {"type": type, "message": "テスト用のエラー"}}


def encode_events(events: Iterable[Event]) -> bytes:
    lines = [f"event: {event['type']}\ndata: {json.dumps(event)}\n\n" for event in events]
    return "".join(lines).encode()
