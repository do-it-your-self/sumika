import type { LoggedInUser } from "./cognito";

// 開発中に、この PC の画面からだけ、ログインを飛ばす。
// 本当に使わせてよいかは API が確かめるので、ここを書き換えても、本番のログインは飛ばせない

/** ログインを飛ばすか。startup.bat で起動して、この PC で開いたときだけ飛ばす。 */
export function skipsLogin(): boolean {
  return (
    import.meta.env.DEV &&
    import.meta.env.VITE_DEVELOPMENT_LOGIN === "true" &&
    ["localhost", "127.0.0.1"].includes(window.location.hostname)
  );
}

/** ログイン中の人の代わり。どの画面も開けるように、会社にする。 */
export function getDevelopmentUser(): LoggedInUser {
  return { email: "開発用の会社", isCompany: true };
}

/** アクセストークンの代わり。backend/app/authentication/development_login.py と同じ値にする。 */
export function getDevelopmentToken(): string {
  return "development-company";
}
