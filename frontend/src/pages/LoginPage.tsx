import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router";
import { AccountConfirmation } from "../authentication/AccountConfirmation";
import { logIn } from "../authentication/cognito";
import {
  type Credentials,
  readCredentials,
} from "../authentication/credentials";
import { FormPanel } from "../authentication/FormPanel";
import { updateLoggedInUser } from "../authentication/logged-in-user";
import { TextField } from "../form-fields/TextField";

export function LoginPage() {
  const queryClient = useQueryClient();
  const { state } = useLocation();
  // 確認コードをまだ入力していない人の、ログインの続き
  const [unconfirmed, setUnconfirmed] = useState<Credentials>();
  const login = useMutation({
    mutationFn: logIn,
    onSuccess: (result, credentials) => {
      if (result === "codeSent") setUnconfirmed(credentials);
    },
    // ログインできなくても、前の人はログアウトしている
    onSettled: () => updateLoggedInUser(queryClient),
  });

  if (unconfirmed) {
    return (
      <AccountConfirmation
        credentials={unconfirmed}
        onBack={() => setUnconfirmed(undefined)}
      />
    );
  }
  return (
    <FormPanel
      title="sumika にログイン"
      submitLabel="ログイン"
      error={login.error}
      onSubmit={(form) => login.mutate(readCredentials(form))}
      footer={
        <>
          <Link to="/signup" state={state} className="underline">
            アカウントを作る
          </Link>
          <Link to="/reset-password" state={state} className="underline">
            パスワードを忘れた
          </Link>
        </>
      }
    >
      <TextField
        label="メールアドレス"
        name="email"
        type="email"
        autoComplete="username"
        // 確認コードの画面から戻ったときに、直せるように残す
        defaultValue={login.variables?.email}
      />
      <TextField
        label="パスワード"
        name="password"
        type="password"
        autoComplete="current-password"
      />
    </FormPanel>
  );
}
