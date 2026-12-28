import { type RefObject, useEffect, useRef, useState } from "react";
import type { ChatQuestion, ConversationDetail } from "../api";
import { type CircledView, screenOf } from "../circling/circled-view";
import type { Viewpoint } from "../house-viewer/viewpoint";
import {
  type Exchange,
  historyOf,
  receiveEvent,
  restoreExchanges,
  startExchange,
} from "./conversation";
import { streamAnswer } from "./stream-answer";

export interface Conversation {
  exchanges: Exchange[];
  isAnswering: boolean;
  ask: (question: string) => void;
  /** 答えを待つのをやめ、次の質問を送れるようにする */
  stop: () => void;
  /** 最後の質問の答えが最後まで届かなかったときに、同じ質問をもう一度送る */
  askAgain: () => void;
}

/** 家についての質問と答え。画面を開いている間の質問を、1 つの会話として残す。 */
export function useConversation(
  propertyId: number,
  viewpointRef: RefObject<Viewpoint>,
  /** 次の質問に付ける、囲んだ画面 */
  circled: CircledView | null,
  /** 続ける会話。無ければ、新しく始める */
  saved: ConversationDetail | undefined,
): Conversation {
  const [exchanges, setExchanges] = useState<Exchange[]>(() => {
    if (saved) return restoreExchanges(saved);
    return [];
  });
  const answeringRef = useRef<AbortController | null>(null);
  // 答えが 1 つも残っていない間は無い
  const conversationIdRef = useRef(saved?.id);

  // 画面を離れたら、答えの残りを受け取らない
  useEffect(() => () => answeringRef.current?.abort(), []);

  async function send(
    earlier: Exchange[],
    question: string,
    circled: CircledView | null,
  ) {
    // 続けて 2 回押されても、1 回だけ送る
    if (answeringRef.current) return;
    const answering = new AbortController();
    answeringRef.current = answering;

    let exchange = startExchange(earlier.length, question, circled);
    setExchanges([...earlier, exchange]);
    const body: ChatQuestion = {
      question,
      history: historyOf(earlier),
      viewpoint: viewpointRef.current,
    };
    if (circled) {
      body.viewpoint = circled.viewpoint;
      body.screen = screenOf(circled);
    }
    for await (const event of streamAnswer(
      propertyId,
      body,
      conversationIdRef.current,
      answering.signal,
    )) {
      // 止めたあとに届いたものは、書き足さない
      if (answering.signal.aborted) return;
      if (event.type === "conversation_saved") {
        conversationIdRef.current = event.conversation_id;
      }
      exchange = receiveEvent(exchange, event);
      setExchanges([...earlier, exchange]);
    }
    answeringRef.current = null;
  }

  const last = exchanges.at(-1);

  function stop() {
    if (!answeringRef.current || !last) return;
    answeringRef.current.abort();
    answeringRef.current = null;
    setExchanges([
      ...exchanges.slice(0, -1),
      { ...last, progress: { type: "stopped" } },
    ]);
  }

  return {
    exchanges,
    isAnswering: last?.progress.type === "answering",
    ask: (question) => send(exchanges, question, circled),
    stop,
    askAgain: () => {
      if (last) send(exchanges.slice(0, -1), last.question, last.circled);
    },
  };
}
