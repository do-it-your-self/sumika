import { useQuery } from "@tanstack/react-query";
import { Outlet, useMatch } from "react-router";
import { loggedInUserOptions } from "../authentication/logged-in-user";
import { HomeHeader } from "./HomeHeader";
import { HomeMenu } from "./HomeMenu";

/** ホーム画面と、そのメニューから開く画面の枠。メニューは、ログインした人にだけ出す。 */
export function HomeLayout() {
  const { data: user } = useQuery(loggedInUserOptions);
  const inSettings = useMatch("/company/properties/:propertyId/*") !== null;

  return (
    // data-light は、明るい画面の印（index.css と index.html）
    <div data-light className="flex min-h-dvh flex-col bg-paper text-ink">
      <HomeHeader user={user} />
      <div className="flex flex-1 flex-col lg:flex-row">
        {user && (
          // 図に描く画面は場所が要るので、狭い画面では、設定の間だけメニューを隠す
          <div
            data-in-settings={inSettings}
            className="data-[in-settings=true]:max-lg:hidden lg:flex"
          >
            <HomeMenu isCompany={user.isCompany} />
          </div>
        )}
        <main className="min-w-0 flex-1 p-4 sm:p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
