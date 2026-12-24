import { useQuery } from "@tanstack/react-query";
import { Link, Outlet } from "react-router";
import { getCurrentCompanyOptions } from "../api/@tanstack/react-query.gen";
import { LoginCheckFailure } from "../authentication/LoginCheckFailure";
import { LogOutButton } from "../authentication/LogOutButton";

/** 会社の管理画面の枠。中の画面は、会社を確かめられてから出す。 */
export function CompanyLayout() {
  const company = useQuery({
    ...getCurrentCompanyOptions(),
    // API が理由を返したとき（会社の登録が済んでいないなど）は、試し直さずに、すぐに知らせる
    retry: (failureCount, { detail }) => !detail && failureCount < 3,
  });

  return (
    <>
      <header className="flex flex-wrap items-center justify-between gap-x-6 border-white/10 border-b px-4 py-4 sm:px-8">
        <Link to="/company" className="break-keep font-bold text-lg">
          sumika 会社の管理画面
        </Link>
        {/* 会社名が出たときに下の画面が動かないように、いつも 1 行分の場所を取る */}
        <p className="order-last min-h-6 w-full truncate text-white/70 sm:order-none sm:w-0 sm:flex-1">
          {company.data?.name}
        </p>
        <LogOutButton />
      </header>
      <main className="px-4 py-8 sm:px-8">
        {company.isError && <LoginCheckFailure reason={company.error.detail} />}
        {/* 読み直しに失敗しても、入力の途中の画面を消さない */}
        {company.data && <Outlet />}
      </main>
    </>
  );
}
