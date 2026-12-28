import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import type { PropertyDetail, ViewingLinkDetail } from "../api";
import {
  createViewingLinkMutation,
  listViewingLinksQueryKey,
} from "../api/@tanstack/react-query.gen";
import { describeHidden } from "../properties/describe-property";
import { readReason } from "../property-documents/explain-failure";
import { ConfirmDialog } from "./ConfirmDialog";

const MUTATION_KEY = ["createViewingLink"];

/** 内見用の URL を発行するボタン。公開していない物件では、ダイアログで確かめてから発行する。 */
export function IssueLinkButton({ property }: { property: PropertyDetail }) {
  const queryClient = useQueryClient();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const path = { property_id: property.id };
  const issuing = useMutation({
    ...createViewingLinkMutation(),
    mutationKey: MUTATION_KEY,
    onSuccess: (link) => {
      queryClient.setQueryData<ViewingLinkDetail[]>(
        listViewingLinksQueryKey({ path }),
        (links = []) => [link, ...links],
      );
      dialogRef.current?.close();
    },
  });
  const isHidden = describeHidden(property) !== undefined;

  function issue() {
    // ボタンが押せなくなる前に 2 回押されても、1 本だけ発行する
    if (queryClient.isMutating({ mutationKey: MUTATION_KEY })) return;
    issuing.mutate({ path });
  }

  function start() {
    if (!isHidden) {
      issue();
      return;
    }
    issuing.reset();
    dialogRef.current?.showModal();
  }

  let failure: string | undefined;
  if (issuing.isError) {
    failure =
      readReason(issuing.error) ??
      "発行できませんでした。通信の状態を確かめて、もう一度試してください";
  }

  return (
    <div className="grid justify-items-start gap-2">
      <button
        type="button"
        disabled={issuing.isPending}
        onClick={start}
        className="rounded-lg bg-accent px-5 font-bold text-background leading-10 disabled:opacity-60"
      >
        URL を発行する
      </button>
      {isHidden && (
        <ConfirmDialog
          ref={dialogRef}
          question="非公開ですが、閲覧できる URL を発行しますか？"
          action="発行する"
          isSending={issuing.isPending}
          failure={failure}
          onConfirm={issue}
        />
      )}
      {!isHidden && failure && (
        <p role="alert" className="text-alert">
          {failure}
        </p>
      )}
    </div>
  );
}
