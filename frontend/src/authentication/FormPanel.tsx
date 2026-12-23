import { type ReactNode, type SubmitEvent, useEffect } from "react";
import { describeError } from "./error-message";

interface FormPanelProps {
  title: string;
  /** 入力欄 */
  children: ReactNode;
  submitLabel: string;
  isPending: boolean;
  error: Error | null;
  /** エラーと同じ場所に出す知らせ */
  notice?: ReactNode;
  /** 入力した値を受け取って、送信する */
  onSubmit: (form: FormData) => void;
  /** 送信するほかに、できること */
  footer: ReactNode;
}

/** ログインするための画面の枠。見出し、入力欄、エラー、送信のボタンを並べる。 */
export function FormPanel({
  title,
  children,
  submitLabel,
  isPending,
  error,
  notice,
  onSubmit,
  footer,
}: FormPanelProps) {
  // 画面には短い文しか出さないので、元のエラーはコンソールに残す
  useEffect(() => {
    if (error) console.error(error);
  }, [error]);

  function submit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    onSubmit(new FormData(event.currentTarget));
  }

  return (
    <main className="grid min-h-dvh place-items-center p-4">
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
            disabled={isPending}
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
