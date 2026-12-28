import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import type { ViewingLinkDetail } from "../api";
import {
  disableViewingLinkMutation,
  listViewingLinksQueryKey,
} from "../api/@tanstack/react-query.gen";
import { readReason } from "../property-documents/explain-failure";
import { ConfirmDialog } from "./ConfirmDialog";

interface DisableLinkButtonProps {
  propertyId: number;
  link: ViewingLinkDetail;
}

/** 内見用の URL を 1 本だけ無効にするボタン。元に戻せないので、ダイアログで確かめる。 */
export function DisableLinkButton({
  propertyId,
  link,
}: DisableLinkButtonProps) {
  const queryClient = useQueryClient();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const disabling = useMutation({
    ...disableViewingLinkMutation(),
    onSuccess: (disabled) => {
      dialogRef.current?.close();
      queryClient.setQueryData<ViewingLinkDetail[]>(
        listViewingLinksQueryKey({ path: { property_id: propertyId } }),
        (links = []) =>
          links.map((one) => {
            if (one.id === disabled.id) return disabled;
            return one;
          }),
      );
    },
  });

  let failure: string | undefined;
  if (disabling.isError) {
    failure =
      readReason(disabling.error) ??
      "無効にできませんでした。通信の状態を確かめて、もう一度試してください";
  }

  return (
    <>
      <button
        type="button"
        onClick={() => {
          disabling.reset();
          dialogRef.current?.showModal();
        }}
        className="text-alert leading-10 underline"
      >
        無効にする
      </button>
      <ConfirmDialog
        ref={dialogRef}
        question="この URL を無効にしますか？ 元には戻せません。"
        action="無効にする"
        isSending={disabling.isPending}
        failure={failure}
        onConfirm={() =>
          disabling.mutate({ path: { viewing_link_id: link.id } })
        }
      />
    </>
  );
}
