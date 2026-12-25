import { useQuery } from "@tanstack/react-query";
import { Outlet } from "react-router";
import { getCurrentCompanyOptions } from "../api/@tanstack/react-query.gen";
import { LoginCheckFailure } from "../authentication/LoginCheckFailure";
import { retryUnlessAnswered } from "../query-client";

/** 物件の管理の枠。中の画面は、会社を確かめられてから出す。 */
export function CompanyLayout() {
  const company = useQuery({
    ...getCurrentCompanyOptions(),
    retry: retryUnlessAnswered,
  });

  return (
    <>
      {company.isError && <LoginCheckFailure reason={company.error.detail} />}
      {/* 読み直しに失敗しても、入力の途中の画面を消さない */}
      {company.data && <Outlet />}
    </>
  );
}
