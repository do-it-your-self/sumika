import { type RefObject, useId } from "react";

interface ConfirmDialogProps {
  ref: RefObject<HTMLDialogElement | null>;
  question: string;
  /** 進めるボタンの名前 */
  action: string;
  isSending: boolean;
  failure?: string;
  onConfirm: () => void;
}

/** 発行や無効にする前に、進めてよいかを確かめるダイアログ。 */
export function ConfirmDialog({
  ref,
  question,
  action,
  isSending,
  failure,
  onConfirm,
}: ConfirmDialogProps) {
  const id = useId();
  return (
    <dialog
      ref={ref}
      aria-labelledby={id}
      // 送っている間に閉じると、失敗しても気づけない
      onCancel={(event) => {
        if (isSending) event.preventDefault();
      }}
      className="m-auto w-[min(26rem,calc(100%-2rem))] rounded-2xl bg-panel text-foreground backdrop:bg-black/40"
    >
      <div className="grid gap-4 p-6">
        <h2 id={id} className="wrap-anywhere break-keep font-bold text-lg">
          {question}
        </h2>
        {failure && (
          <p role="alert" className="text-alert">
            {failure}
          </p>
        )}
        <div className="flex flex-wrap justify-end gap-3">
          <button
            type="button"
            disabled={isSending}
            onClick={() => ref.current?.close()}
            className="rounded-lg border border-line px-5 leading-10 disabled:opacity-60"
          >
            やめる
          </button>
          <button
            type="button"
            disabled={isSending}
            onClick={onConfirm}
            className="rounded-lg bg-accent px-5 font-bold text-background leading-10 disabled:opacity-60"
          >
            {action}
          </button>
        </div>
      </div>
    </dialog>
  );
}
