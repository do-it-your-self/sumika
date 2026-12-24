import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router";
import { getCurrentUserOptions } from "../api/@tanstack/react-query.gen";
import type { LoggedInUser } from "./cognito";
import { LoginCheckFailure } from "./LoginCheckFailure";
import { LogOutButton } from "./LogOutButton";
import { loggedInUserOptions } from "./logged-in-user";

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
  // 会社は一般ユーザーではないので、会社の管理画面で確かめる
  const currentUser = useQuery({
    ...getCurrentUserOptions(),
    enabled: !user.isCompany,
  });

  return (
    <div className="mt-2 flex flex-wrap items-baseline gap-x-6 gap-y-2">
      <p className="wrap-anywhere">ログイン：{user.email}</p>
      {user.isCompany && (
        <Link to="/company" className="-my-2 leading-10 underline">
          会社の管理画面
        </Link>
      )}
      <Link to="/conversations" className="-my-2 leading-10 underline">
        会話の履歴
      </Link>
      <Link to="/memos" className="-my-2 leading-10 underline">
        メモの一覧
      </Link>
      <LogOutButton />
      {currentUser.isError && <LoginCheckFailure />}
    </div>
  );
}
