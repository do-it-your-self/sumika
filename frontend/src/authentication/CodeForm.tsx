import { type UseMutationResult, useMutation } from "@tanstack/react-query";
import { type ReactNode, useEffect, useRef } from "react";
import { TextField } from "../form-fields/TextField";
import { FormPanel } from "./FormPanel";

interface CodeFormProps {
  title: string;
  submitLabel: string;
  /** コードの送り先 */
  email: string;
  /** 開いたときに出す知らせ */
  notice?: string;
  /** 入力したコードの送信。エラーを出し、コードを送り直したら消す */
  submission: Pick<UseMutationResult, "error" | "reset">;
  onSubmit: (code: string, form: FormData) => void;
  resendCode: (email: string) => Promise<void>;
  /** メールアドレスを間違えていたときに、前の画面に戻る */
  onBack: () => void;
  /** コードのほかの入力欄 */
  children?: ReactNode;
}

/** メールで届いた確認コードを入力するフォーム。 */
export function CodeForm({
  title,
  submitLabel,
  email,
  notice,
  submission,
  onSubmit,
  resendCode,
  onBack,
  children,
}: CodeFormProps) {
  const resending = useMutation({ mutationFn: () => resendCode(email) });
  const error = submission.error ?? resending.error;
  let status = notice;
  if (resending.isSuccess) status = "コードを送り直しました";
  if (error) status = undefined;

  // 押したボタンごと前の画面が消えるので、次に使う入力欄へ移す
  const codeInput = useRef<HTMLInputElement>(null);
  useEffect(() => codeInput.current?.focus(), []);

  return (
    <FormPanel
      title={title}
      submitLabel={submitLabel}
      error={error}
      notice={status}
      onSubmit={(form) => {
        resending.reset();
        // 日本語入力のまま打った全角の数字も受け付ける
        const code = String(form.get("code")).normalize("NFKC").trim();
        onSubmit(code, form);
      }}
      footer={
        <button
          type="button"
          disabled={resending.isPending}
          className="underline"
          onClick={() => {
            submission.reset();
            resending.mutate();
          }}
        >
          コードを送り直す
        </button>
      }
    >
      {/* アカウントを作る画面と並びをそろえて、ボタンの位置を変えない。続けて 2 回押しても、別のボタンに当たらない */}
      <div className="grid gap-2 text-sm text-white/70">
        メールアドレス
        <div className="flex items-center gap-4 py-3 text-base text-white">
          <span className="wrap-anywhere grow">{email}</span>
          <button
            type="button"
            aria-label="メールアドレスを入れ直す"
            className="-my-2 shrink-0 text-sm/10 underline"
            onClick={onBack}
          >
            入れ直す
          </button>
        </div>
      </div>
      <TextField
        ref={codeInput}
        label="メールに届いたコード"
        name="code"
        inputMode="numeric"
        autoComplete="one-time-code"
      />
      {children}
    </FormPanel>
  );
}
