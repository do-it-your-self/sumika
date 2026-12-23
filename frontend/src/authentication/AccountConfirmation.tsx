import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { confirmAccount, logIn, resendCode } from "./cognito";
import type { Credentials } from "./credentials";
import { FormPanel } from "./FormPanel";
import { loggedInUserOptions } from "./logged-in-user";
import { TextField } from "./TextField";

interface AccountConfirmationProps {
  /** 確認が済んだら、このままログインする */
  credentials: Credentials;
  /** メールアドレスを間違えていたときに、前の画面に戻る */
  onBack: () => void;
}

/** メールで届いた確認コードを入力する画面。 */
export function AccountConfirmation({
  credentials,
  onBack,
}: AccountConfirmationProps) {
  const queryClient = useQueryClient();
  const { queryKey } = loggedInUserOptions;
  const confirmation = useMutation({
    mutationFn: async (code: string) => {
      await confirmAccount(credentials.email, code);
      await logIn(credentials);
    },
    onSuccess: () => queryClient.invalidateQueries({ queryKey }),
  });
  const resending = useMutation({
    mutationFn: () => resendCode(credentials.email),
  });

  // 押したボタンごと前の画面が消えるので、次に使う入力欄へ移す
  const codeInput = useRef<HTMLInputElement>(null);
  useEffect(() => codeInput.current?.focus(), []);

  return (
    <FormPanel
      title="メールを確認する"
      submitLabel="確認してログインする"
      isPending={confirmation.isPending}
      error={confirmation.error ?? resending.error}
      notice={resending.isSuccess && "コードを送り直しました"}
      onSubmit={(form) => {
        resending.reset();
        // 日本語入力のまま打った全角の数字も受け付ける
        const code = String(form.get("code")).normalize("NFKC").trim();
        confirmation.mutate(code);
      }}
      footer={
        <>
          <button
            type="button"
            disabled={resending.isPending}
            className="underline"
            onClick={() => {
              confirmation.reset();
              resending.mutate();
            }}
          >
            コードを送り直す
          </button>
          <button type="button" className="underline" onClick={onBack}>
            メールアドレスを入れ直す
          </button>
        </>
      }
    >
      <TextField
        ref={codeInput}
        label={`${credentials.email} に届いたコード`}
        name="code"
        inputMode="numeric"
        autoComplete="one-time-code"
      />
    </FormPanel>
  );
}
