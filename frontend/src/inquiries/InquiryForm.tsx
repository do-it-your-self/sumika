import { useMutation } from "@tanstack/react-query";
import { type SubmitEvent, useRef, useState } from "react";
import { readReason } from "../property-documents/explain-failure";

interface InquiryFormProps {
  /** 入力欄の名前 */
  label: string;
  /** ボタンの名前 */
  action: string;
  onSend: (body: string) => Promise<unknown>;
}

/** 問い合わせや返信を書いて送る欄。送れなかったときは、書いた文を残す。 */
export function InquiryForm({ label, action, onSend }: InquiryFormProps) {
  const [body, setBody] = useState("");
  // ボタンが押せなくなる前に 2 回押されても、1 回だけ送る
  const isSendingRef = useRef(false);
  const sending = useMutation({
    mutationFn: onSend,
    onSuccess: () => setBody(""),
    onSettled: () => {
      isSendingRef.current = false;
    },
  });

  function send(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (isSendingRef.current || body.trim() === "") return;
    isSendingRef.current = true;
    sending.mutate(body.trim());
  }

  return (
    <form onSubmit={send} className="grid gap-2">
      <div className="flex items-end gap-2">
        {/* 人に届く文は取り消せないので、Enter では送らず、改行にする */}
        <textarea
          aria-label={label}
          placeholder={label}
          rows={1}
          maxLength={2000}
          value={body}
          readOnly={sending.isPending}
          onChange={(event) => setBody(event.target.value)}
          // 文字が 16px より小さいと、iPhone では、押したときに画面が拡大される
          className="field-sizing-content max-h-40 min-w-0 flex-1 resize-none rounded-lg bg-field px-3.5 py-2.5 text-base placeholder:text-foreground/60"
        />
        <button
          type="submit"
          disabled={sending.isPending || body.trim() === ""}
          className="h-11 rounded-lg bg-accent px-4 font-bold text-background text-sm disabled:opacity-60"
        >
          {action}
        </button>
      </div>
      {sending.isError && (
        <p role="alert" className="text-alert text-sm">
          {readReason(sending.error) ??
            "送れませんでした。通信の状態を確かめて、もう一度送ってください"}
        </p>
      )}
    </form>
  );
}
