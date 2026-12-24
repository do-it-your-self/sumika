import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { SubmitEvent } from "react";
import { Link, useNavigate } from "react-router";
import type { DocumentDetail, DocumentText } from "../api";
import { listPropertyDocumentsQueryKey } from "../api/@tanstack/react-query.gen";
import { TextAreaField } from "../form-fields/TextAreaField";
import { TextField } from "../form-fields/TextField";
import { PropertyName } from "./PropertyName";
import { sendText } from "./send-document";

interface DocumentFormProps {
  title: string;
  propertyId: number;
  /** 直す資料。新しく書くときは無い */
  document?: DocumentDetail;
}

/** 資料の題名と本文を書く画面。 */
export function DocumentForm({
  title,
  propertyId,
  document,
}: DocumentFormProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const listPath = `/company/properties/${propertyId}/documents`;
  const saving = useMutation({
    mutationFn: (text: DocumentText) =>
      sendText(propertyId, document?.id, text),
    // 一覧に戻ったときに、前の一覧が見えないようにする
    onSuccess: () =>
      queryClient.invalidateQueries({
        queryKey: listPropertyDocumentsQueryKey({
          path: { property_id: propertyId },
        }),
        refetchType: "all",
      }),
  });

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ送る
    if (queryClient.isMutating()) return;
    // 送っている間にほかの画面へ移ったら、一覧に連れ戻さない
    saving.mutate(readText(new FormData(event.currentTarget)), {
      onSuccess: () => navigate(listPath),
    });
  }

  return (
    <form onSubmit={submit} className="mx-auto max-w-3xl">
      <fieldset disabled={saving.isPending} className="grid grid-cols-1 gap-6">
        <section className="grid gap-5 rounded-2xl bg-panel p-4 sm:p-6">
          <div className="grid gap-1">
            <h1 className="font-bold text-2xl">{title}</h1>
            <PropertyName propertyId={propertyId} />
          </div>
          <TextField
            label="題名"
            name="title"
            defaultValue={document?.title}
            pattern=".*\S.*"
            title="題名を入れてください"
          />
          <TextAreaField
            label="本文（Markdown）"
            name="body"
            rows={12}
            defaultValue={document?.body_md ?? ""}
          />
        </section>
        <div className="grid gap-2">
          {/* 文が出てもボタンが動かないように、場所を空けておく */}
          <p
            role="alert"
            className="wrap-anywhere min-h-10 text-red-300 text-sm"
          >
            {saving.error?.message}
          </p>
          <div className="flex items-center gap-6">
            <button
              type="submit"
              className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-60"
            >
              保存する
            </button>
            {/* 送り始めたら、離れても止まらないので、「やめる」とは出さない */}
            {!saving.isPending && (
              <Link to={listPath} className="leading-10 underline">
                やめる
              </Link>
            )}
          </div>
        </div>
      </fieldset>
    </form>
  );
}

function readText(form: FormData): DocumentText {
  const body = String(form.get("body"));
  const text = { title: String(form.get("title")), body_md: body };
  if (body.trim() === "") return { ...text, body_md: null };
  return text;
}
