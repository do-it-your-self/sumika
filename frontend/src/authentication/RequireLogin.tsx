import { useQuery } from "@tanstack/react-query";
import { Navigate, Outlet, useLocation } from "react-router";
import { loggedInUserOptions } from "./logged-in-user";

/** ログインした人だけに、中の画面を見せる。ほかの人は、ログインの画面へ送る。 */
export function RequireLogin() {
  const { data: user, isPending } = useQuery(loggedInUserOptions);
  const location = useLocation();

  if (isPending) return null;
  if (!user) return <Navigate to="/login" state={{ from: location }} replace />;
  return <Outlet />;
}
