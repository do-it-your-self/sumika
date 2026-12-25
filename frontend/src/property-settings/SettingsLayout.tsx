import { Link, NavLink, Outlet } from "react-router";
import { SETTINGS } from "./settings";

/** 会社が自分の物件を設定する画面の枠。5 つの設定を、タブで行き来する。 */
export function SettingsLayout() {
  return (
    <div className="grid gap-6">
      <div className="mx-auto w-full max-w-5xl">
        {/* 狭い画面ではメニューを出さないので、代わりの戻り道を出す */}
        <Link to="/company" className="leading-10 underline lg:hidden">
          物件の管理へ戻る
        </Link>
        <nav
          aria-label="物件の設定"
          className="flex border-line border-b text-sm"
        >
          {SETTINGS.map(({ address, name }) => (
            <NavLink
              key={address}
              to={address}
              className="-mb-px border-transparent border-b-2 px-2 leading-10 hover:border-line aria-[current=page]:border-accent aria-[current=page]:text-accent sm:px-4"
            >
              {name}
            </NavLink>
          ))}
        </nav>
      </div>
      <div className="min-w-0">
        <Outlet />
      </div>
    </div>
  );
}
