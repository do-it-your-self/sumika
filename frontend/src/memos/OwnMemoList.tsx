import { useQuery } from "@tanstack/react-query";
import { listOwnMemosOptions } from "../api/@tanstack/react-query.gen";
import { MemoList, type ShowPlace } from "./MemoList";

/** 自分がすべての物件に残したメモを、読み込んで並べる。 */
export function OwnMemoList({ onShowPlace }: { onShowPlace?: ShowPlace }) {
  const memos = useQuery(listOwnMemosOptions());

  return (
    <>
      {memos.isLoadingError && (
        <p role="alert" className="text-alert">
          メモを読み込めませんでした。時間をおいて、画面を読み込み直してください
        </p>
      )}
      {memos.data && <MemoList memos={memos.data} onShowPlace={onShowPlace} />}
    </>
  );
}
