import type { LoggedInUser } from "./cognito";

// 開発中に、この PC の画面からだけ、ログインを飛ばす。
// 本当に使わせてよいかは API が確かめるので、ここを書き換えても、本番のログインは飛ばせない

const ROLE_KEY = "developmentRole";

/** ログインを飛ばすか。startup.bat で起動して、この PC で開いたときだけ飛ばす。 */
export function skipsLogin(): boolean {
  return (
    import.meta.env.DEV &&
    import.meta.env.VITE_DEVELOPMENT_LOGIN === "true" &&
    ["localhost", "127.0.0.1"].includes(window.location.hostname)
  );
}

/** ログイン中の人の代わり。どの画面も開けるように、はじめは会社にする。 */
export function getDevelopmentUser(): LoggedInUser {
  const isCompany = sessionStorage.getItem(ROLE_KEY) !== "user";
  return {
    email: isCompany ? "開発用の会社" : "開発用の一般ユーザー",
    isCompany,
  };
}

/** アクセストークンの代わり。backend/app/authentication/development_login.py と同じ値にする。 */
export function getDevelopmentToken(): string {
  return getDevelopmentUser().isCompany
    ? "development-company"
    : "development-user";
}

/** 会社と一般ユーザーを入れ替える。このタブを閉じるまで続く。 */
export function switchDevelopmentRole() {
  const { isCompany } = getDevelopmentUser();
  sessionStorage.setItem(ROLE_KEY, isCompany ? "user" : "company");
}
