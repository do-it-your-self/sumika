import { expect, test } from "vitest";
import type { AnswerEvent } from "../api";
import {
  type Exchange,
  historyOf,
  receiveEvent,
  startExchange,
} from "./conversation";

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

test("続けて質問するときは、答えが最後まで届いたものを、新しい 10 件だけ送る", () => {
  const answered = Array.from({ length: 11 }, (_, id) =>
    receiveEvent(startExchange(id, `質問 ${id}`), {
      type: "answer_end",
      answer: `答え ${id}`,
    }),
  );
  const failed = receive({ type: "answer_failure", reason: "busy" });

  const history = historyOf([...answered, failed]);

  expect(history).toHaveLength(10);
  expect(history[0]).toEqual({ question: "質問 1", answer: "答え 1" });
  expect(history[9]).toEqual({ question: "質問 10", answer: "答え 10" });
});
