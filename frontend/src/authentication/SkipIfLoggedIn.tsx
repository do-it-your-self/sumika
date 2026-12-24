import { useIsMutating, useQuery } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router";
import type { LoggedInUser } from "./cognito";
import { loggedInUserOptions } from "./logged-in-user";

/** ログインするための画面を包む。ログインできたら、もともと開こうとしていた画面へ送る。 */
export function SkipIfLoggedIn() {
  const { data: user, isPending } = useQuery(loggedInUserOptions);
  const { state } = useLocation();
  const isSending = useIsMutating() > 0;

  // 送信の結果が出るまで、画面を替えない。
  // 待つ間に、残っていた前の人のログインを読み直すと、その人の画面が開き、失敗の理由も出せなくなる
  if (isSending) return <Outlet />;
  if (isPending) return null;
  if (user) return <Navigate to={state?.from ?? firstPageOf(user)} replace />;
  return <Outlet />;
}

/** 開こうとしていた画面が無いときに、最初に出す画面。 */
function firstPageOf({ isCompany }: LoggedInUser) {
  if (isCompany) return "/company";
  return "/";
}
