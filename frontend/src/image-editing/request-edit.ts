import {
  editHouseImage,
  type ImageEditEvent,
  type ImageEditFailure,
  type ImageEditRequest,
} from "../api";
import { client } from "../api/client.gen";

const FAILURES: Record<ImageEditFailure["reason"], string> = {
  busy: "混み合っていて、作れませんでした。少し待ってから、もう一度作ってください",
  unavailable: "画像を作る機能を、今は使えません",
  refused:
    "この指示か画像では作れないと、AI に断られました。指示を変えてください",
  timeout: "時間内に作り終わりませんでした。もう一度作ってください",
};

/** 作った画像（JPEG を Base64 にしたもの）か、作れなかった理由。 */
export type EditResult = { picture: string } | { failure: string };

/** 画像と指示を送り、作り終わるのを待つ。 */
export async function requestEdit(
  propertyId: number,
  body: ImageEditRequest,
  signal: AbortSignal,
): Promise<EditResult> {
  let refusal: string | undefined;
  const send = client.getConfig().fetch ?? fetch;
  try {
    const { stream } = await editHouseImage({
      path: { property_id: propertyId },
      body,
      signal,
      // 標準では、失敗すると何度でも送り直す
      sseMaxRetryAttempts: 1,
      // 作り始める前に断られた理由（API キーが無いなど）は、stream には届かない
      fetch: async (...request) => {
        const response = await send(...request);
        if (!response.ok) refusal = await readReason(response);
        return response;
      },
    });
    for await (const event of stream as AsyncIterable<ImageEditEvent>) {
      if (event.type === "edited_image") return { picture: event.picture };
      return { failure: FAILURES[event.reason] };
    }
  } catch (error) {
    // ログインの期限を延ばせなかったときなど、送る前の失敗も、ここに来る
    console.error(error);
  }
  return { failure: refusal ?? FAILURES.busy };
}

/** API が返した理由。サーバーの誤りのときは、文ではない。 */
async function readReason(response: Response): Promise<string | undefined> {
  const answer = await response.json().catch(() => null);
  if (typeof answer?.detail === "string") return answer.detail;
}
