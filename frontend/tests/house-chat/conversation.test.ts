import { expect, test } from "vitest";
import type { AnswerEvent } from "../../src/api";
import {
  type Exchange,
  receiveEvent,
  restoreExchanges,
  startExchange,
} from "../../src/house-chat/conversation";

function receive(...events: AnswerEvent[]): Exchange {
  return events.reduce(receiveEvent, startExchange(0, "窓の幅は？"));
}

test("届いた文と根拠を、段落ごとに書き足す", () => {
  const { paragraphs } = receive(
    { type: "answer_text", paragraph: 0, text: "幅は" },
    { type: "answer_text", paragraph: 0, text: "約 2.00 m です。" },
    {
      type: "answer_basis",
      paragraph: 0,
      basis: { type: "general_knowledge" },
    },
    { type: "answer_text", paragraph: 1, text: "高さは分かりません。" },
  );

  expect(paragraphs).toEqual([
    {
      number: 0,
      text: "幅は約 2.00 m です。",
      bases: [{ type: "general_knowledge" }],
    },
    { number: 1, text: "高さは分かりません。", bases: [] },
  ]);
});

test("途中で失敗しても、それまでに届いた文は残す", () => {
  const exchange = receive(
    { type: "answer_text", paragraph: 0, text: "幅は" },
    { type: "answer_failure", reason: "busy" },
  );

  expect(exchange.paragraphs).toHaveLength(1);
  expect(exchange.progress).toEqual({ type: "failed", reason: "busy" });
});

test("答えるのを断られたら、それまでに届いた文を消す", () => {
  const exchange = receive(
    { type: "answer_text", paragraph: 0, text: "幅は" },
    { type: "answer_failure", reason: "refused" },
  );

  expect(exchange.paragraphs).toEqual([]);
});

test("区切りが答えから始まるときは、質問の無いやり取りにする", () => {
  const exchanges = restoreExchanges([
    {
      id: 2,
      role: "assistant",
      paragraphs: [],
      created_at: "2027-01-01T00:01:00Z",
    },
    {
      id: 3,
      role: "user",
      body: "高さは？",
      circled: null,
      created_at: "2027-01-02T00:00:00Z",
    },
    {
      id: 4,
      role: "assistant",
      paragraphs: [{ text: "2 m", bases: [] }],
      created_at: "2027-01-02T00:01:00Z",
    },
  ]);

  expect(
    exchanges.map(({ id, question, askedAt, answeredAt }) => [
      id,
      question,
      askedAt,
      answeredAt,
    ]),
  ).toEqual([
    [2, undefined, undefined, "2027-01-01T00:01:00Z"],
    [4, "高さは？", "2027-01-02T00:00:00Z", "2027-01-02T00:01:00Z"],
  ]);
});
