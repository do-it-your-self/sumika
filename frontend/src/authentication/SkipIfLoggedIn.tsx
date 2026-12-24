import { useQuery } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router";
import type { LoggedInUser } from "./cognito";
import { loggedInUserOptions } from "./logged-in-user";

/** ログインするための画面を包む。ログインできたら、もともと開こうとしていた画面へ送る。 */
export function SkipIfLoggedIn() {
  const { data: user, isPending } = useQuery(loggedInUserOptions);
  const { state } = useLocation();

  if (isPending) return null;
  if (user) return <Navigate to={state?.from ?? firstPageOf(user)} replace />;
  return <Outlet />;
}

/** 開こうとしていた画面が無いときに、最初に出す画面。 */
function firstPageOf({ isCompany }: LoggedInUser) {
  if (isCompany) return "/company";
  return "/";
}
