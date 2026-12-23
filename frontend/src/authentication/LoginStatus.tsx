import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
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
      <Link to="/signup" className="underline">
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
    onSuccess: () => forgetLoggedInUser(queryClient),
  });

  return (
    <div className="mt-2 flex flex-wrap items-baseline gap-x-6 gap-y-2">
      <p className="wrap-anywhere">ログイン：{user.email}</p>
      <button
        type="button"
        disabled={logout.isPending}
        className="underline"
        onClick={() => logout.mutate()}
      >
        ログアウト
      </button>
      {currentUser.isError && (
        <p role="alert" className="w-full text-red-300">
          API で、このログインを確かめられませんでした
        </p>
      )}
    </div>
  );
}
