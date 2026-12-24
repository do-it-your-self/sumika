import {
  onlineManager,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query";
import { Link } from "react-router";
import { getCurrentUserOptions } from "../api/@tanstack/react-query.gen";
import { type LoggedInUser, logOut } from "./cognito";
import { forgetLoggedInUser, loggedInUserOptions } from "./logged-in-user";

/** だれがログインしているか。ログインしていなければ、ログインするための画面へのリンクを出す。 */
export function LoginStatus() {
  const { data: user, isPending } = useQuery(loggedInUserOptions);

  if (isPending) return null;
  if (user) return <LoggedIn user={user} />;
  return (
    <nav className="mt-6 flex items-center gap-6">
      <Link
        to="/login"
        className="rounded-lg bg-accent px-5 py-3 font-bold text-background"
      >
        ログイン
      </Link>
      <Link to="/signup" className="leading-10 underline">
        アカウントを作る
      </Link>
    </nav>
  );
}

function LoggedIn({ user }: { user: LoggedInUser }) {
  const queryClient = useQueryClient();
  const currentUser = useQuery(getCurrentUserOptions());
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
    <div className="mt-2 flex flex-wrap items-baseline gap-x-6 gap-y-2">
      <p className="wrap-anywhere">ログイン：{user.email}</p>
      <button
        type="button"
        disabled={logout.isPending}
        className="-my-2 leading-10 underline"
        onClick={() => logout.mutate()}
      >
        ログアウト
      </button>
      {currentUser.isError && (
        <p role="alert" className="w-full text-red-300">
          ログインを確かめられませんでした。時間をおいても直らなければ、ログインし直してください
        </p>
      )}
    </div>
  );
}
