import { QueryClient } from "@tanstack/react-query";

/** API が理由を返したとき（見られない物件など）は、試し直さずに、すぐに知らせる。 */
export function retryUnlessAnswered(
  failureCount: number,
  { detail }: { detail?: unknown },
) {
  return !detail && failureCount < 3;
}

/** 画面とテストの両方で、同じ設定のものを使う。 */
export function createQueryClient() {
  return new QueryClient({
    defaultOptions: {
      mutations: {
        // 通信が切れていても、つながるまで待たずに送り、失敗したことを画面に出す
        networkMode: "always",
        // 送った値（パスワードなど）の記録を、画面を離れたらすぐに捨てる
        gcTime: 0,
      },
    },
  });
}
