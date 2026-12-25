import { getDevelopmentUser, switchDevelopmentRole } from "./development-login";

/** 開発中に、会社と一般ユーザーの両方の画面を試すためのボタン。 */
export function SwitchRoleButton() {
  return (
    <button
      type="button"
      className="-my-2 shrink-0 leading-10 underline"
      onClick={() => {
        switchDevelopmentRole();
        // 前の役の画面が、次の役で API を呼んで断られないように、画面ごと読み込み直す
        window.location.reload();
      }}
    >
      {getDevelopmentUser().isCompany
        ? "一般ユーザーに切り替える"
        : "会社に切り替える"}
    </button>
  );
}
