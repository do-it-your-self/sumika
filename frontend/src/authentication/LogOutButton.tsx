import { skipsLogin } from "./development-login";
import { SwitchRoleButton } from "./SwitchRoleButton";
import { useLogOut } from "./use-log-out";

export function LogOutButton() {
  // ログインを飛ばしているときは、ログアウトするものが無い
  if (skipsLogin()) return <SwitchRoleButton />;
  return <CognitoLogOutButton />;
}

function CognitoLogOutButton() {
  const logout = useLogOut();

  return (
    <button
      type="button"
      disabled={logout.isPending}
      className="-my-2 shrink-0 leading-10 underline disabled:opacity-60"
      onClick={() => logout.mutate()}
    >
      ログアウト
    </button>
  );
}
