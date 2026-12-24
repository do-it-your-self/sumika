export interface Credentials {
  email: string;
  password: string;
}

/** フォームに入力された、メールアドレスとパスワード。 */
export function readCredentials(form: FormData): Credentials {
  return {
    email: readEmail(form),
    password: String(form.get("password")),
  };
}

export function readEmail(form: FormData) {
  // Cognito が大文字と小文字を区別するので、どう入力しても同じ人になるようにそろえる
  return String(form.get("email")).toLowerCase();
}
