import { useQuery } from "@tanstack/react-query";
import { Outlet } from "react-router";
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { HomeHeader } from "./HomeHeader";
import { HomeMenu } from "./HomeMenu";

/** ホーム画面と、そのメニューから開く画面の枠。メニューは、ログインした人にだけ出す。 */
export function HomeLayout() {
  const { data: user } = useQuery(loggedInUserOptions);

  return (
    // data-light は、明るい画面の印（index.css と index.html）
    <div data-light className="flex min-h-dvh flex-col bg-paper text-ink">
      <HomeHeader user={user} />
      <div className="flex flex-1 flex-col lg:flex-row">
        {user && <HomeMenu isCompany={user.isCompany} />}
        <main className="min-w-0 flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
