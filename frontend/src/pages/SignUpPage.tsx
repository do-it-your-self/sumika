import { useMutation } from "@tanstack/react-query";
import { useState } from "react";
import { Link, useLocation } from "react-router";
import { AccountConfirmation } from "../authentication/AccountConfirmation";
import { createAccount } from "../authentication/cognito";
import {
  type Credentials,
  readCredentials,
} from "../authentication/credentials";
import { FormPanel } from "../authentication/FormPanel";
import { NewPasswordField } from "../authentication/NewPasswordField";
import { TextField } from "../form-fields/TextField";

export function SignUpPage() {
  const { state } = useLocation();
  const [created, setCreated] = useState<Credentials>();
  const signUp = useMutation({
    mutationFn: createAccount,
    onSuccess: (_, credentials) => setCreated(credentials),
  });

  if (created) {
    return (
      <AccountConfirmation
        credentials={created}
        onBack={() => setCreated(undefined)}
      />
    );
  }
  return (
    <FormPanel
      title="アカウントを作る"
      submitLabel="アカウントを作る"
      error={signUp.error}
      onSubmit={(form) => signUp.mutate(readCredentials(form))}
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
        defaultValue={signUp.variables?.email}
      />
      <NewPasswordField label="パスワード" />
    </FormPanel>
  );
}
