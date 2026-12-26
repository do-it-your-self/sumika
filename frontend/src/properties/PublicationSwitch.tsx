import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useId, useRef } from "react";
import type { PropertyDetail } from "../api";
import {
  listCompanyPropertiesQueryKey,
  listListedPropertiesQueryKey,
  savePublicationMutation,
} from "../api/@tanstack/react-query.gen";
import { readReason } from "../property-documents/explain-failure";
import { describeHidden } from "./describe-property";

/** 物件の公開と非公開を切り替えるスイッチ。押すと、ダイアログで確かめてから切り替える。 */
export function PublicationSwitch({ property }: { property: PropertyDetail }) {
  const queryClient = useQueryClient();
  const dialogRef = useRef<HTMLDialogElement>(null);
  const id = useId();
  const mutationKey = ["savePublication", property.id];
  const saving = useMutation({
    ...savePublicationMutation(),
    mutationKey,
    onSuccess: (saved) => {
      queryClient.setQueryData<PropertyDetail[]>(
        listCompanyPropertiesQueryKey(),
        (properties) => properties?.map((row) => replaceSame(row, saved)),
      );
      // 非公開にした物件が、物件一覧に一瞬でも見えないように、覚えている一覧を捨てる
      queryClient.removeQueries({ queryKey: listListedPropertiesQueryKey() });
      dialogRef.current?.close();
    },
  });
  const { question, effect, action } = describeSwitching(property);

  function ask() {
    saving.reset();
    dialogRef.current?.showModal();
  }

  function save() {
    // ボタンが押せなくなる前に 2 回押されても、1 回だけ送る
    if (queryClient.isMutating({ mutationKey })) return;
    saving.mutate({
      path: { property_id: property.id },
      body: { published: !property.published },
    });
  }

  let failure: string | undefined;
  if (saving.isError) {
    failure =
      readReason(saving.error) ??
      "切り替えられませんでした。通信の状態を確かめて、もう一度試してください";
  }

  return (
    <>
      <button
        type="button"
        role="switch"
        aria-checked={property.published}
        aria-label={`${property.name} の公開`}
        aria-describedby={`${id}-state`}
        onClick={ask}
        className="group flex items-center gap-2 py-1"
      >
        <span className="flex h-6 w-11 shrink-0 rounded-full bg-line p-0.5 group-aria-checked:justify-end group-aria-checked:bg-accent">
          <span className="size-5 rounded-full bg-white" />
        </span>
        <span id={`${id}-state`}>{describeHidden(property) ?? "公開中"}</span>
      </button>
      <dialog
        ref={dialogRef}
        aria-labelledby={`${id}-question`}
        aria-describedby={`${id}-effect`}
        // 送っている間に閉じると、失敗しても気づけない
        onCancel={(event) => {
          if (saving.isPending) event.preventDefault();
        }}
        className="m-auto w-[min(26rem,calc(100%-2rem))] rounded-2xl bg-panel text-foreground backdrop:bg-black/40"
      >
        <div className="grid gap-4 p-6">
          <h2 id={`${id}-question`} className="font-bold text-lg">
            {question}
          </h2>
          <p id={`${id}-effect`}>{effect}</p>
          {failure && (
            <p role="alert" className="text-alert">
              {failure}
            </p>
          )}
          <div className="flex flex-wrap justify-end gap-3">
            <button
              type="button"
              disabled={saving.isPending}
              onClick={() => dialogRef.current?.close()}
              className="rounded-lg border border-line px-5 leading-10 disabled:opacity-60"
            >
              やめる
            </button>
            <button
              type="button"
              disabled={saving.isPending}
              onClick={save}
              className="rounded-lg bg-accent px-5 font-bold text-background leading-10 disabled:opacity-60"
            >
              {action}
            </button>
          </div>
        </div>
      </dialog>
    </>
  );
}

function replaceSame(row: PropertyDetail, saved: PropertyDetail) {
  if (row.id === saved.id) return saved;
  return row;
}

/** ダイアログに出す、切り替えると何が起きるか。 */
function describeSwitching(property: PropertyDetail) {
  if (property.published) {
    return {
      question: `「${property.name}」を非公開にしますか？`,
      effect: "物件一覧から消え、一般ユーザーは内見できなくなります。",
      action: "非公開にする",
    };
  }
  // 掲載を始める日時がまだ先なら、API が今に早める
  const start = describeHidden({ ...property, published: true });
  let effect = "物件一覧に、すぐに出ます。";
  if (start)
    effect = `「${start}」の予定を待たずに、物件一覧に、すぐに出ます。`;
  return {
    question: `「${property.name}」を公開しますか？`,
    effect,
    action: "公開する",
  };
}
