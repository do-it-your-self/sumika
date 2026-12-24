import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { listOwnMemosOptions } from "../api/@tanstack/react-query.gen";
import { firstPageOf } from "../authentication/first-page";
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { MemoList } from "../memos/MemoList";

/** 自分が残したメモを見返し、書いた場所へ戻る画面。 */
export function MemosPage() {
  const memos = useQuery(listOwnMemosOptions());
  const { data: user } = useQuery(loggedInUserOptions);

  return (
    <main className="mx-auto grid max-w-6xl content-start gap-6 p-4 sm:p-8">
      <div>
        {user && (
          <Link to={firstPageOf(user)} className="leading-10 underline">
            物件の一覧へ戻る
          </Link>
        )}
        <h1 className="font-bold text-2xl">メモの一覧</h1>
      </div>
      {memos.isLoadingError && (
        <p role="alert" className="text-red-300">
          メモを読み込めませんでした。時間をおいて、画面を読み込み直してください
        </p>
      )}
      {memos.data && <MemoList memos={memos.data} />}
    </main>
  );
}
