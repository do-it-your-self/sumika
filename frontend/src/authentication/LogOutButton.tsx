import {
  onlineManager,
  useMutation,
  useQueryClient,
} from "@tanstack/react-query";
import { logOut } from "./cognito";
import { skipsLogin } from "./development-login";
import { forgetLoggedInUser } from "./logged-in-user";
import { SwitchRoleButton } from "./SwitchRoleButton";

export function LogOutButton() {
  // ログインを飛ばしているときは、ログアウトするものが無い
  if (skipsLogin()) return <SwitchRoleButton />;
  return <CognitoLogOutButton />;
}

function CognitoLogOutButton() {
  const queryClient = useQueryClient();
  const logout = useMutation({
    mutationFn: logOut,
    onSuccess: () => {
      forgetLoggedInUser(queryClient);
      // 入力したパスワードは、React の中などにも残る。画面を読み込み直して、まとめて消す。
      // 通信が切れているときは、画面が出なくなるので読み込み直さない
      if (onlineManager.isOnline()) window.location.reload();
    },
  });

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
