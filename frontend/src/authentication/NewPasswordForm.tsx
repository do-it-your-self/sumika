import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useRef } from "react";
import { CodeForm } from "./CodeForm";
import { changePassword, logIn, sendPasswordResetCode } from "./cognito";
import type { Credentials } from "./credentials";
import { updateLoggedInUser } from "./logged-in-user";
import { NewPasswordField } from "./NewPasswordField";

interface NewPasswordFormProps {
  email: string;
  /** メールアドレスを間違えていたときに、前の画面に戻る */
  onBack: () => void;
}

/** 届いた確認コードと新しいパスワードを入れて、パスワードを変える画面。 */
export function NewPasswordForm({ email, onBack }: NewPasswordFormProps) {
  const queryClient = useQueryClient();
  // もう変え終わったパスワード
  const changedTo = useRef<string>(undefined);
  const change = useMutation({
    mutationFn: async ({
      code,
      ...credentials
    }: Credentials & { code: string }) => {
      // ログインだけに失敗して、やり直したときは変えない。コードは 1 回しか使えない
      if (changedTo.current !== credentials.password) {
        await changePassword(credentials, code);
        changedTo.current = credentials.password;
      }
      // ログインできなくても、前の人はログアウトしている
      await logIn(credentials).finally(() => updateLoggedInUser(queryClient));
    },
  });

  return (
    <CodeForm
      title="パスワードを変える"
      submitLabel="変更してログインする"
      email={email}
      notice="登録のあるアドレスなら、コードが届きます"
      submission={change}
      onSubmit={(code, form) =>
        change.mutate({ code, email, password: String(form.get("password")) })
      }
      resendCode={sendPasswordResetCode}
      onBack={onBack}
    >
      <NewPasswordField label="新しいパスワード" />
    </CodeForm>
  );
}
