import { useQuery } from "@tanstack/react-query";
import { listOwnMemosOptions } from "../api/@tanstack/react-query.gen";
import { MemoList } from "../memos/MemoList";

/** 自分が残したメモを見返し、書いた場所へ戻る画面。 */
export function MemosPage() {
  const memos = useQuery(listOwnMemosOptions());

  return (
    <div className="grid max-w-6xl gap-6">
      <h1 className="font-bold text-2xl">メモの一覧</h1>
      {memos.isLoadingError && (
        <p role="alert" className="text-alert">
          メモを読み込めませんでした。時間をおいて、画面を読み込み直してください
        </p>
      )}
      {memos.data && <MemoList memos={memos.data} />}
    </div>
  );
}
