import { useEffect, useRef, useState } from "react";
import {
  type Exchange,
  historyOf,
  receiveEvent,
  startExchange,
} from "./conversation";
import { streamAnswer } from "./stream-answer";

export interface Conversation {
  exchanges: Exchange[];
  isAnswering: boolean;
  ask: (question: string) => void;
  /** 最後の質問に答えられなかったときに、同じ質問をもう一度送る */
  askAgain: () => void;
}

/** 家についての質問と答え。画面を開いている間だけ残る。 */
export function useConversation(scanKey: string): Conversation {
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const answeringRef = useRef<AbortController | null>(null);

  // 画面を離れたら、答えの残りを受け取らない
  useEffect(() => () => answeringRef.current?.abort(), []);

  async function send(earlier: Exchange[], question: string) {
    // 続けて 2 回押されても、1 回だけ送る
    if (answeringRef.current) return;
    const answering = new AbortController();
    answeringRef.current = answering;

    let exchange = startExchange(earlier.length, question);
    setExchanges([...earlier, exchange]);
    const body = { question, history: historyOf(earlier) };
    for await (const event of streamAnswer(scanKey, body, answering.signal)) {
      exchange = receiveEvent(exchange, event);
      setExchanges([...earlier, exchange]);
    }
    answeringRef.current = null;
  }

  const last = exchanges.at(-1);
  return {
    exchanges,
    isAnswering: last?.progress.type === "answering",
    ask: (question) => send(exchanges, question),
    askAgain: () => {
      if (last) send(exchanges.slice(0, -1), last.question);
    },
  };
}
