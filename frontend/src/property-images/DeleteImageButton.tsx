import { useMutation, useQueryClient } from "@tanstack/react-query";
import { Trash2 } from "lucide-react";
import {
  deletePropertyImageMutation,
  listCompanyPropertiesQueryKey,
} from "../api/@tanstack/react-query.gen";
import { readReason } from "../property-documents/explain-failure";

/** 物件の画像を 1 枚消すボタン。 */
export function DeleteImageButton({ imageId }: { imageId: number }) {
  const queryClient = useQueryClient();
  const deletion = useMutation({
    ...deletePropertyImageMutation(),
    // 新しい一覧が届くまで、もう一度押せないようにする
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: listCompanyPropertiesQueryKey(),
      }),
  });

  function confirmAndDelete() {
    if (!window.confirm("この画像を消します。元に戻せません。")) return;
    deletion.mutate({ path: { image_id: imageId } });
  }

  return (
    <>
      {deletion.isError && (
        <p role="alert" className="rounded-2xl bg-black/50 px-4 py-2 text-sm">
          {readReason(deletion.error) ??
            "消せませんでした。通信の状態を確かめて、もう一度試してください"}
        </p>
      )}
      <button
        type="button"
        aria-label="この画像を消す"
        title="消す"
        disabled={deletion.isPending}
        onClick={confirmAndDelete}
        className="grid size-11 shrink-0 place-items-center rounded-full bg-black/50 hover:bg-black/80 disabled:opacity-50"
      >
        <Trash2 aria-hidden="true" className="size-5" />
      </button>
    </>
  );
}
