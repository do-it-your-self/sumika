import { type AnswerEvent, askAboutHouse, type ChatQuestion } from "../api";

/**
 * 質問を送り、答えを、届いたところから順に渡す。
 * つながらないときや途中で切れたときも、最後に answer_failure を渡す。
 */
export async function* streamAnswer(
  propertyId: number,
  question: ChatQuestion,
  /** 続ける会話。無ければ、新しい会話として残る */
  conversationId: number | undefined,
  signal: AbortSignal,
): AsyncGenerator<AnswerEvent> {
  try {
    const { stream } = await askAboutHouse({
      path: { property_id: propertyId },
      query: { conversation_id: conversationId },
      body: question,
      signal,
      // 標準では、失敗すると何度でも送り直す
      sseMaxRetryAttempts: 1,
    });
    for await (const event of stream as AsyncIterable<AnswerEvent>) {
      yield event;
      if (event.type === "answer_end" || event.type === "answer_failure")
        return;
    }
  } catch (error) {
    // ログインの期限を延ばせなかったときなど、質問を送る前の失敗も、ここに来る
    console.error(error);
  }
  yield { type: "answer_failure", reason: "busy" };
}
