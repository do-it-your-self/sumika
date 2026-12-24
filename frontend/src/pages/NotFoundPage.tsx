import { Link } from "react-router";

/** 無いアドレスを開いたときの画面。 */
export function NotFoundPage() {
  return (
    <main className="grid min-h-dvh place-content-center justify-items-center gap-4 p-4">
      <h1 className="font-bold text-2xl">ページが見つかりません</h1>
      <Link to="/" className="leading-10 underline">
        トップページへ
      </Link>
    </main>
  );
}
