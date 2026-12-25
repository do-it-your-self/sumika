import { Box, Search } from "lucide-react";
import { Link } from "react-router";
import type { LoggedInUser } from "../authentication/cognito";
import { MyPageButton } from "./MyPageButton";

/** ホーム画面の上の帯。検索とマイページは、ログインした人にだけ出す。 */
export function HomeHeader({ user }: { user?: LoggedInUser | null }) {
  return (
    <header className="flex min-h-15 flex-wrap items-center justify-between gap-x-8 gap-y-3 border-line border-b bg-white px-4 py-2 sm:px-6">
      <Link to="/" className="flex items-center gap-2 font-bold text-lg">
        <span className="grid size-9 place-items-center rounded-xl bg-wood text-white">
          <Box aria-hidden="true" className="size-5" />
        </span>
        sumika
      </Link>
      {user && (
        <>
          <SearchField />
          <MyPageButton user={user} />
        </>
      )}
    </header>
  );
}

/** 検索はまだできないので、打てないようにしておく。 */
function SearchField() {
  return (
    <div
      title="検索（準備中）"
      className="relative order-last w-full sm:order-none sm:mr-auto sm:w-0 sm:max-w-md sm:flex-1"
    >
      <Search
        aria-hidden="true"
        className="absolute top-2 left-3 size-4 text-ink/60"
      />
      <input
        type="search"
        disabled
        aria-label="物件の検索（準備中）"
        placeholder="物件名・エリア・設計特徴で検索..."
        className="block h-8 w-full cursor-not-allowed rounded-full border border-line bg-paper pr-4 pl-9 text-sm placeholder:text-ink/60"
      />
    </div>
  );
}
