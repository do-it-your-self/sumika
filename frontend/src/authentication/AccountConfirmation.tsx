import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CodeForm } from "./CodeForm";
import { confirmAccount, logIn, resendCode } from "./cognito";
import type { Credentials } from "./credentials";
import { updateLoggedInUser } from "./logged-in-user";

interface AccountConfirmationProps {
  /** 確認が済んだら、このままログインする */
  credentials: Credentials;
  /** メールアドレスを間違えていたときに、前の画面に戻る */
  onBack: () => void;
}

/** 作ったアカウントのメールアドレスを、届いた確認コードで確かめる画面。 */
export function AccountConfirmation({
  credentials,
  onBack,
}: AccountConfirmationProps) {
  const queryClient = useQueryClient();
  const confirmation = useMutation({
    mutationFn: async (code: string) => {
      await confirmAccount(credentials.email, code);
      // ログインできなくても、前の人はログアウトしている
      await logIn(credentials).finally(() => updateLoggedInUser(queryClient));
    },
  });

  return (
    <CodeForm
      title="メールを確認する"
      submitLabel="確認してログインする"
      email={credentials.email}
      submission={confirmation}
      onSubmit={(code) => confirmation.mutate(code)}
      resendCode={resendCode}
      onBack={onBack}
    />
  );
}
