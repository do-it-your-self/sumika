export interface Credentials {
  email: string;
  password: string;
}

/** フォームに入力された、メールアドレスとパスワード。 */
export function readCredentials(form: FormData): Credentials {
  return {
    // Cognito が大文字と小文字を区別するので、どう入力しても同じ人になるようにそろえる
    email: String(form.get("email")).toLowerCase(),
    password: String(form.get("password")),
  };
}
