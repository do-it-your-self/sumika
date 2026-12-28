import type {
  AnswerEvent,
  AnswerFailure,
  Basis,
  ChatTurn,
  CircledPlace,
  ConversationDetail,
} from "../api";
import type { CircledView } from "../circling/circled-view";

export type { Basis };
export type FailureReason = AnswerFailure["reason"];

export interface Paragraph {
  number: number;
  text: string;
  bases: Basis[];
}

/** 質問と、その答え。 */
export interface Exchange {
  id: number;
  question: string;
  /** 画面を囲んで質問したときの、囲んだ所。囲んでいなければ空 */
  places: CircledPlace[];
  /** もう一度質問するときに送る、囲んだ画面 */
  circled: CircledView | null;
  paragraphs: Paragraph[];
  progress:
    | { type: "answering" }
    /** answer は、続けて質問するときに送る、答えの全文 */
    | { type: "answered"; answer: string }
    | { type: "failed"; reason: FailureReason }
    /** 利用者が、答えを待つのをやめた */
    | { type: "stopped" };
}

export function startExchange(
  id: number,
  question: string,
  circled: CircledView | null,
): Exchange {
  return {
    id,
    question,
    places: circled?.places ?? [],
    circled,
    paragraphs: [],
    progress: { type: "answering" },
  };
}

/** 残っている会話を、続けて質問できる形にする。 */
export function restoreExchanges({ messages }: ConversationDetail): Exchange[] {
  const exchanges: Exchange[] = [];
  for (const message of messages) {
    if (message.role === "user") {
      const exchange = startExchange(exchanges.length, message.body, null);
      exchanges.push({ ...exchange, places: message.circled ?? [] });
      continue;
    }
    // 質問と答えは、いつも組で残っている
    const asked = exchanges[exchanges.length - 1];
    exchanges[exchanges.length - 1] = {
      ...asked,
      paragraphs: message.paragraphs.map((paragraph, number) => ({
        ...paragraph,
        number,
      })),
      progress: { type: "answered", answer: message.body },
    };
  }
  return exchanges;
}

/** 届いたものを、答えに書き足す。 */
export function receiveEvent(exchange: Exchange, event: AnswerEvent): Exchange {
  switch (event.type) {
    case "answer_text":
      return changeParagraph(exchange, event.paragraph, (paragraph) => ({
        ...paragraph,
        text: paragraph.text + event.text,
      }));
    case "answer_basis":
      return changeParagraph(exchange, event.paragraph, (paragraph) => ({
        ...paragraph,
        bases: [...paragraph.bases, event.basis],
      }));
    case "conversation_saved":
      return exchange;
    case "answer_end":
      return {
        ...exchange,
        progress: { type: "answered", answer: event.answer },
      };
    case "answer_failure":
      return fail(exchange, event.reason);
  }
}

/** 続けて質問するときに送る、それまでのやり取り。最後まで答えが届いたものだけを送る。 */
export function historyOf(exchanges: Exchange[]): ChatTurn[] {
  return exchanges.flatMap(({ question, progress }) => {
    if (progress.type !== "answered") return [];
    return [{ question, answer: progress.answer }];
  });
}

function changeParagraph(
  exchange: Exchange,
  number: number,
  change: (paragraph: Paragraph) => Paragraph,
): Exchange {
  const paragraphs = [...exchange.paragraphs];
  // 段落は、番号の順に、抜けずに届く
  const paragraph = paragraphs[number] ?? { number, text: "", bases: [] };
  paragraphs[number] = change(paragraph);
  return { ...exchange, paragraphs };
}

function fail(exchange: Exchange, reason: FailureReason): Exchange {
  const failed: Exchange = {
    ...exchange,
    progress: { type: "failed", reason },
  };
  // 答えるのを断ったときは、それまでに書いた文も使えない
  if (reason === "refused") return { ...failed, paragraphs: [] };
  return failed;
}
