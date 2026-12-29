import { OwnMemoList } from "../memos/OwnMemoList";

/** 自分が残したメモを見返し、書いた場所へ戻る画面。 */
export function MemosPage() {
  return (
    <div className="grid max-w-6xl gap-6">
      <h1 className="font-bold text-2xl">メモの一覧</h1>
      <OwnMemoList />
    </div>
  );
}
