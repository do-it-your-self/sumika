import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router";
import { sendPasswordResetCode } from "../authentication/cognito";
import { readEmail } from "../authentication/credentials";
import { FormPanel } from "../authentication/FormPanel";
import { NewPasswordForm } from "../authentication/NewPasswordForm";
import { TextField } from "../form-fields/TextField";

/** パスワードを忘れた人が、メールで届く確認コードを使って、決め直す画面。 */
export function ResetPasswordPage() {
  const { state } = useLocation();
  // コードを送ったメールアドレス
  const [sentTo, setSentTo] = useState<string>();
  const sending = useMutation({
    mutationFn: sendPasswordResetCode,
    onSuccess: (_, email) => setSentTo(email),
  });

  if (sentTo) {
    return (
      <NewPasswordForm email={sentTo} onBack={() => setSentTo(undefined)} />
    );
  }
  return (
    <FormPanel
      title="パスワードを忘れた"
      submitLabel="コードを送る"
      error={sending.error}
      onSubmit={(form) => sending.mutate(readEmail(form))}
      footer={
        <Link to="/login" state={state} className="underline">
          ログイン
        </Link>
      }
    >
      <TextField
        label="メールアドレス"
        name="email"
        type="email"
        autoComplete="username"
        // 確認コードの画面から戻ったときに、直せるように残す
        defaultValue={sending.variables}
      />
    </FormPanel>
  );
}
