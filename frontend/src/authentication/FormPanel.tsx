import { useIsMutating, useQueryClient } from "@tanstack/react-query";
import { type ReactNode, type SubmitEvent, useEffect } from "react";
import { describeError } from "./error-message";

interface FormPanelProps {
  title: string;
  /** 入力欄 */
  children: ReactNode;
  submitLabel: string;
  error: Error | null;
  /** エラーと同じ場所に出す知らせ */
  notice?: ReactNode;
  /** 入力した値を受け取って、送信する */
  onSubmit: (form: FormData) => void;
  /** 送信するほかに、できること */
  footer: ReactNode;
  /** 画面の左上に置く、前の画面へ戻るボタン */
  backButton?: ReactNode;
}

/** ログインするための画面の枠。見出し、入力欄、エラー、送信のボタンを並べる。 */
export function FormPanel({
  title,
  children,
  submitLabel,
  error,
  notice,
  onSubmit,
  footer,
  backButton,
}: FormPanelProps) {
  const queryClient = useQueryClient();
  // ログインが同時に 2 つ動くと、ログアウトしても、使えるトークンが残る。
  // 前の画面で送ったものも、終わるまで待つ
  const isSending = useIsMutating() > 0;

  // 画面には短い文しか出さないので、元のエラーはコンソールに残す
  useEffect(() => {
    if (error) console.error(error);
  }, [error]);

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    // 押した直後は、まだボタンが押せる。続けて押しても、1 回だけ送る
    if (queryClient.isMutating()) return;
    onSubmit(new FormData(event.currentTarget));
  }

  return (
    // 低い画面でも左上のボタンが枠に重ならないように、上下を空ける。
    // ボタンの無い画面も同じだけ空けて、画面が替わっても枠を動かさない
    <main className="relative grid min-h-dvh place-items-center px-4 py-18">
      {backButton && <div className="absolute top-4 left-4">{backButton}</div>}
      <form
        onSubmit={submit}
        className="grid w-full max-w-md gap-5 rounded-2xl bg-panel p-8"
      >
        <h1 className="font-bold text-2xl">{title}</h1>
        {children}
        <div className="grid gap-2">
          {/* 文が出てもボタンが動かないように、場所を空けておく。狭い画面では 2 行になる */}
          <div className="min-h-10 text-sm sm:min-h-5">
            <p role="alert" className="text-red-300">
              {error && describeError(error)}
            </p>
            <p role="status">{notice}</p>
          </div>
          <button
            type="submit"
            disabled={isSending}
            className="rounded-lg bg-accent px-5 py-3 font-bold text-background disabled:opacity-60"
          >
            {submitLabel}
          </button>
        </div>
        {/* 指で押しやすいように、間隔は変えずに、押せる高さだけを広げる */}
        <div className="-my-2.5 flex flex-wrap gap-x-6 text-sm/10">
          {footer}
        </div>
      </form>
    </main>
  );
}
