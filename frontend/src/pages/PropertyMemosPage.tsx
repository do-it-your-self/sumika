import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";
import { listOwnMemosOptions } from "../api/@tanstack/react-query.gen";
import { MemoGrid } from "../memos/MemoList";
import { returnTo } from "../viewing/place-to-return";

/** この物件に自分が残したメモを見返し、書いた場所へ戻る設定。 */
export function PropertyMemosPage() {
  const propertyId = Number(useParams().propertyId);
  const memos = useQuery(listOwnMemosOptions());
  const own = memos.data?.filter((memo) => memo.property_id === propertyId);

  return (
    <div className="mx-auto max-w-5xl">
      <h3 className="sr-only">メモ</h3>
      {memos.isLoadingError && (
        <p role="alert" className="text-alert">
          メモを読み込めませんでした。時間をおいて、画面を読み込み直してください
        </p>
      )}
      {own?.length === 0 && <p>メモはまだありません</p>}
      {own && own.length > 0 && (
        <MemoGrid
          memos={own}
          linkState={returnTo(`/company/properties/${propertyId}/memos`)}
        />
      )}
    </div>
  );
}
