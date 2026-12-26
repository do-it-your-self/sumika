import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SubmitEvent, useRef, useState } from "react";
import { useNavigate } from "react-router";
import type { DocumentDetail, DocumentText } from "../api";
import { listPropertyDocumentsQueryKey } from "../api/@tanstack/react-query.gen";
import { BackButton } from "../back-arrow/BackArrow";
import { LeaveDialog } from "../back-arrow/LeaveDialog";
import { TextAreaField } from "../form-fields/TextAreaField";
import { TextField } from "../form-fields/TextField";
import { identify } from "./choose-files";
import { FileDropZone } from "./FileDropZone";
import { AttachedFilePicture, ChosenFilePicture } from "./FilePicture";
import { FileTile } from "./FileTile";
import { useDocumentDraft } from "./use-document-draft";

interface DocumentFormProps {
  /** 画面には出さず、読み上げで伝える見出し */
  title: string;
  propertyId: number;
  /** 直す資料。新しく書くときは無い */
  document?: DocumentDetail;
  /** 新しく書く資料に、初めから添えておくファイル */
  files?: File[];
}

/** 資料のタイトルと特記事項を書き、ファイルを添える画面。 */
export function DocumentForm({
  title,
  propertyId,
  document,
  files,
}: DocumentFormProps) {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const draft = useDocumentDraft(propertyId, document, files);
  const leaveDialogRef = useRef<HTMLDialogElement>(null);
  const [hasTextChange, setHasTextChange] = useState(false);
  const listPath = `/company/properties/${propertyId}/documents`;
  const saving = useMutation({
    mutationFn: draft.save,
    // 途中で失敗しても、送れた分は変わっている。一覧に戻ったときに、前の一覧が見えないようにする
    onSettled: () =>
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

  function goBack() {
    // 送り始めたら、離れても止まらないので、確かめない
    const loses = hasTextChange || draft.hasFileChange;
    if (loses && !saving.isPending) leaveDialogRef.current?.showModal();
    else navigate(listPath);
  }

  return (
    <div className="grid gap-4">
      <BackButton name="資料の一覧へ戻る" onBack={goBack} />
      <LeaveDialog
        ref={leaveDialogRef}
        question="保存しないで、資料の一覧へ戻りますか？"
        to={listPath}
        name="資料の一覧へ戻る"
      />
      <form
        onSubmit={submit}
        onChange={() => setHasTextChange(true)}
        className="mx-auto w-full max-w-5xl"
      >
        <fieldset
          disabled={saving.isPending}
          className="grid grid-cols-1 items-start gap-6 lg:grid-cols-2"
        >
          <section className="grid gap-5 rounded-2xl bg-panel p-4 sm:p-6">
            <h3 className="sr-only">{title}</h3>
            <TextField
              label="タイトル"
              name="title"
              defaultValue={document?.title}
              pattern=".*\S.*"
              title="タイトルを入れてください"
            />
            <TextAreaField
              label="特記事項"
              name="body"
              rows={12}
              defaultValue={document?.body_md ?? ""}
            />
            <div className="grid gap-2">
              {/* 文が出てもボタンが動かないように、場所を空けておく */}
              <div className="wrap-anywhere min-h-10 text-sm">
                <p role="alert" className="text-alert">
                  {saving.error?.message}
                </p>
                <p role="status">
                  {saving.isPending &&
                    draft.chosen.length > 0 &&
                    `ファイルを送っています（残り ${draft.chosen.length}）`}
                </p>
              </div>
              <button
                type="submit"
                className="justify-self-start rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-60"
              >
                保存する
              </button>
            </div>
          </section>
          <section className="grid gap-3 @container rounded-2xl bg-panel p-4 sm:p-6">
            <h4 className="mb-2 font-bold text-xl">PDF・画像</h4>
            <FileDropZone onChoose={draft.choose} disabled={saving.isPending} />
            <ul className="grid grid-cols-2 gap-x-3 gap-y-4 @sm:grid-cols-3">
              {draft.attached.map((file) => (
                <FileTile
                  key={file.id}
                  name={file.original_name}
                  type={file.content_type}
                  bytes={file.bytes}
                  picture={<AttachedFilePicture file={file} />}
                  onRemove={() => draft.remove(file.id)}
                />
              ))}
              {draft.chosen.map((file) => (
                <FileTile
                  key={identify(file)}
                  name={file.name}
                  type={file.type}
                  bytes={file.size}
                  picture={<ChosenFilePicture file={file} />}
                  onRemove={() => draft.cancelChoice(file)}
                />
              ))}
            </ul>
            <div role="alert" className="wrap-anywhere text-alert text-sm">
              {draft.refusals.map((reason) => (
                <p key={reason}>{reason}</p>
              ))}
            </div>
          </section>
        </fieldset>
      </form>
    </div>
  );
}

function readText(form: FormData): DocumentText {
  const body = String(form.get("body"));
  const text = { title: String(form.get("title")), body_md: body };
  if (body.trim() === "") return { ...text, body_md: null };
  return text;
}
