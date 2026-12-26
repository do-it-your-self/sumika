import { useMutation, useQueryClient } from "@tanstack/react-query";
import { ImagePlus, Trash2 } from "lucide-react";
import { type ChangeEvent, useState } from "react";
import {
  type PropertyDetail,
  removePropertyThumbnail,
  replacePropertyThumbnail,
} from "../api";
import { listCompanyPropertiesQueryKey } from "../api/@tanstack/react-query.gen";
import { readReason } from "../property-documents/explain-failure";
import { explainWrongImage, THUMBNAIL_TYPES } from "./choose-thumbnail";
import { PropertyThumbnail } from "./PropertyThumbnail";

/** 物件のサムネイル。押すと、画像を選べる。 */
export function ThumbnailPicker({ property }: { property: PropertyDetail }) {
  const { id, name, thumbnail_id } = property;
  const queryClient = useQueryClient();
  const [refusal, setRefusal] = useState<string>();
  const change = useMutation({
    /** 画像を渡さなければ、サムネイルを外す */
    mutationFn: async (file?: File) => {
      const path = { property_id: id };
      if (file) {
        await replacePropertyThumbnail({
          path,
          body: { file },
          throwOnError: true,
        });
      } else {
        await removePropertyThumbnail({ path, throwOnError: true });
      }
    },
    // 新しい一覧が届くまで、送っている間の見た目のままにする
    onSettled: () =>
      queryClient.invalidateQueries({
        queryKey: listCompanyPropertiesQueryKey(),
      }),
  });

  function choose({ currentTarget }: ChangeEvent<HTMLInputElement>) {
    const file = currentTarget.files?.[0];
    if (!file) return;
    const reason = explainWrongImage(file);
    setRefusal(reason);
    if (reason) change.reset();
    else change.mutate(file);
    // 同じ画像を、もう一度選べるようにする
    currentTarget.value = "";
  }

  function confirmAndRemove() {
    if (!window.confirm(`「${name}」の画像を外します。`)) return;
    setRefusal(undefined);
    change.mutate(undefined);
  }

  let action = "画像を選ぶ";
  let actionInFull = `${name} の画像を選ぶ`;
  if (thumbnail_id !== null) {
    action = "変える";
    actionInFull = `${name} の画像を変える`;
  }
  let failure = refusal;
  if (change.isError) {
    failure =
      readReason(change.error) ??
      "画像を変えられませんでした。通信の状態を確かめて、もう一度試してください";
  }

  return (
    <>
      <div className="relative col-start-2 row-start-1 grid place-content-center overflow-hidden bg-field sm:row-span-3">
        <PropertyThumbnail id={thumbnail_id}>
          <ImagePlus
            aria-hidden="true"
            className="mb-8 size-7 text-foreground/70"
          />
        </PropertyThumbnail>
        <label className="group absolute inset-0 cursor-pointer has-disabled:cursor-default has-focus-visible:outline-2 has-focus-visible:outline-foreground has-focus-visible:-outline-offset-2">
          <span
            data-empty={thumbnail_id === null}
            className="absolute right-2 bottom-2 rounded-full bg-panel/90 px-3 text-xs leading-7 group-hover:bg-panel data-[empty=true]:inset-x-0 data-[empty=true]:bottom-1/2 data-[empty=true]:translate-y-8 data-[empty=true]:bg-transparent data-[empty=true]:text-center"
          >
            {change.isPending && "保存しています"}
            {!change.isPending && action}
          </span>
          <input
            type="file"
            aria-label={actionInFull}
            accept={THUMBNAIL_TYPES.join()}
            disabled={change.isPending}
            onChange={choose}
            className="sr-only"
          />
        </label>
        {thumbnail_id !== null && !change.isPending && (
          <button
            type="button"
            aria-label={`${name} の画像を外す`}
            title="外す"
            onClick={confirmAndRemove}
            className="group absolute top-1 right-1 grid size-10 place-content-center rounded-full"
          >
            {/* 画像を隠しすぎないように、押せる範囲より小さく見せる */}
            <span className="grid size-8 place-content-center rounded-full bg-panel/90 shadow-sm group-hover:bg-panel">
              <Trash2 aria-hidden="true" className="size-4" />
            </span>
          </button>
        )}
      </div>
      {failure && (
        <p
          role="alert"
          className="col-span-2 px-5 pb-4 text-alert sm:col-span-1"
        >
          {failure}
        </p>
      )}
    </>
  );
}
