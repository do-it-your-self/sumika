import { useQuery } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router";
import { loggedInUserOptions } from "./logged-in-user";

/** ログインするための画面を包む。ログインできたら、もともと開こうとしていた画面へ送る。 */
export function SkipIfLoggedIn() {
  const { data: user, isPending } = useQuery(loggedInUserOptions);
  const { state } = useLocation();

  if (isPending) return null;
  if (user) return <Navigate to={state?.from ?? "/"} replace />;
  return <Outlet />;
}
