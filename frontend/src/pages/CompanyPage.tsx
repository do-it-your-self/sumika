import { useQuery } from "@tanstack/react-query";
import { getCurrentCompanyOptions } from "../api/@tanstack/react-query.gen";
import { LoginCheckFailure } from "../authentication/LoginCheckFailure";
import { LogOutButton } from "../authentication/LogOutButton";

/** 不動産会社が、物件を登録して内見に出すための画面。 */
export function CompanyPage() {
  const company = useQuery({
    ...getCurrentCompanyOptions(),
    // API が理由を返したとき（会社の登録が済んでいないなど）は、試し直さずに、すぐに知らせる
    retry: (failureCount, { detail }) => !detail && failureCount < 3,
  });

  return (
    <>
      <header className="flex items-center justify-between gap-6 border-white/10 border-b px-8 py-4">
        <div className="sm:flex sm:items-center sm:gap-4">
          <h1 className="break-keep font-bold text-lg sm:shrink-0">
            sumika 会社の管理画面
          </h1>
          {/* 会社名が出たときに下の画面が動かないように、場所を空けておく */}
          <p className="wrap-anywhere min-h-6 text-white/70">
            {company.data?.name}
          </p>
        </div>
        <LogOutButton />
      </header>
      <main className="p-8">
        {company.isError && <LoginCheckFailure reason={company.error.detail} />}
        {company.isSuccess && <p>物件の登録は準備中です</p>}
      </main>
    </>
  );
}
