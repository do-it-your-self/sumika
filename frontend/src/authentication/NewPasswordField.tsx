import { TextField } from "../form-fields/TextField";

/** これから使うパスワードを決める欄。条件は Cognito の設定に合わせる。 */
export function NewPasswordField({ label }: { label: string }) {
  return (
    <TextField
      label={`${label}（英大文字・小文字・数字を含む 8 文字以上）`}
      name="password"
      type="password"
      autoComplete="new-password"
      minLength={8}
    />
  );
}
