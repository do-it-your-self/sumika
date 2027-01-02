import type {
  AnswerEvent,
  AnswerFailure,
  Basis,
  ChatMessagePage,
  CircledPlace,
} from "../api";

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
  /** 読み込んだ区切りが答えから始まると、質問はまだ無い */
  question?: string;
  /** 質問した日時 */
  askedAt?: string;
  /** 前に画面を囲んで質問したときの、囲んだ所。囲んでいなければ空 */
  places: CircledPlace[];
  paragraphs: Paragraph[];
  /** 答えた日時。届いている途中は、最後に届いた日時 */
  answeredAt?: string;
  progress:
    | { type: "answering" }
    /** suggestsInquiry は、担当者への問い合わせを勧めるか */
    | { type: "answered"; suggestsInquiry: boolean }
    | { type: "failed"; reason: FailureReason }
    /** 利用者が、答えを待つのをやめた */
    | { type: "stopped" };
}

export function startExchange(id: number, question: string): Exchange {
  return {
    id,
    question,
    askedAt: new Date().toISOString(),
    places: [],
    paragraphs: [],
    progress: { type: "answering" },
  };
}

/** 残っている質問と答え（古い順）を、画面に並べる形にする。 */
export function restoreExchanges(
  messages: ChatMessagePage["messages"],
): Exchange[] {
  const exchanges: Exchange[] = [];
  let asked: Extract<(typeof messages)[number], { role: "user" }> | undefined;
  for (const message of messages) {
    if (message.role === "user") {
      asked = message;
      continue;
    }
    // ID は答えのものを使う。前の区切りを読んで質問が付いても、変わらない
    exchanges.push({
      id: message.id,
      question: asked?.body,
      askedAt: asked?.created_at,
      places: asked?.circled ?? [],
      paragraphs: message.paragraphs.map((paragraph, number) => ({
        ...paragraph,
        number,
      })),
      answeredAt: message.created_at,
      // 前に残した答えでは、勧めない
      progress: { type: "answered", suggestsInquiry: false },
    });
    asked = undefined;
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
    case "answer_end":
      return {
        ...exchange,
        answeredAt: new Date().toISOString(),
        progress: { type: "answered", suggestsInquiry: event.suggests_inquiry },
      };
    case "answer_failure":
      return fail(exchange, event.reason);
  }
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
  return { ...exchange, paragraphs, answeredAt: new Date().toISOString() };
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
