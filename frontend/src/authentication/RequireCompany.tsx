import { useQuery } from "@tanstack/react-query";
import { Navigate, Outlet } from "react-router";
import { loggedInUserOptions } from "./logged-in-user";

/** 不動産会社だけに、中の画面を見せる。一般ユーザーは、トップページへ送る。RequireLogin の中に置く。 */
export function RequireCompany() {
  const { data: user } = useQuery(loggedInUserOptions);

  if (!user?.isCompany) return <Navigate to="/" replace />;
  return <Outlet />;
}
