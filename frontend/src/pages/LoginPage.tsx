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
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { TextField } from "../authentication/TextField";

export function LoginPage() {
  const queryClient = useQueryClient();
  const { queryKey } = loggedInUserOptions;
  const { state } = useLocation();
  // 確認コードをまだ入力していない人の、ログインの続き
  const [unconfirmed, setUnconfirmed] = useState<Credentials>();
  const login = useMutation({
    mutationFn: logIn,
    onSuccess: async (result, credentials) => {
      if (result === "codeSent") {
        setUnconfirmed(credentials);
        return;
      }
      await queryClient.invalidateQueries({ queryKey });
    },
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
      isPending={login.isPending}
      error={login.error}
      onSubmit={(form) => login.mutate(readCredentials(form))}
      footer={
        <Link to="/signup" state={state} className="underline">
          アカウントを作る
        </Link>
      }
    >
      <TextField
        label="メールアドレス"
        name="email"
        type="email"
        autoComplete="username"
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
