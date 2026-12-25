import { ChevronDown, UserRound } from "lucide-react";
import { useRef } from "react";
import type { LoggedInUser } from "../authentication/cognito";
import { skipsLogin } from "../authentication/development-login";
import { useLogOut } from "../authentication/use-log-out";

/** 押すと、だれがログインしているかと、ログアウトするかを確かめるダイアログを出す。 */
export function MyPageButton({ user }: { user: LoggedInUser }) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const close = () => dialogRef.current?.close();
  // ログインを飛ばしているときは、ログアウトするものが無い
  const canLogOut = !skipsLogin();

  return (
    <>
      <button
        type="button"
        aria-haspopup="dialog"
        onClick={() => dialogRef.current?.showModal()}
        className="flex shrink-0 items-center gap-2 rounded-full border border-line bg-paper py-1 pr-3 pl-4 font-bold text-sm hover:border-wood"
      >
        <span className="grid size-7 place-items-center rounded-full bg-wood text-white">
          <UserRound aria-hidden="true" className="size-4" />
        </span>
        マイページ
        <ChevronDown aria-hidden="true" className="size-4" />
      </button>
      <dialog
        ref={dialogRef}
        aria-label="マイページ"
        className="m-auto w-[min(24rem,calc(100%-2rem))] rounded-2xl bg-white p-6 text-ink backdrop:bg-black/40"
      >
        {canLogOut && (
          <h2 className="font-bold text-lg">ログアウトしますか？</h2>
        )}
        <p className="wrap-anywhere mt-2 text-ink/70 text-sm">
          ログイン：{user.email}
        </p>
        {!canLogOut && (
          <p className="mt-4 text-sm">
            ログインを飛ばして起動しているので、ログアウトはできません。アカウントでログインするときは、startup.bat
            -RequireLogin で起動してください
          </p>
        )}
        <div className="mt-6 flex flex-wrap items-center justify-end gap-3">
          <button
            type="button"
            onClick={close}
            className="rounded-lg px-4 py-2.5 hover:bg-paper"
          >
            {canLogOut && "やめる"}
            {!canLogOut && "閉じる"}
          </button>
          {canLogOut && <ConfirmButton />}
        </div>
      </dialog>
    </>
  );
}

function ConfirmButton() {
  const logout = useLogOut();

  return (
    <button
      type="button"
      disabled={logout.isPending}
      onClick={() => logout.mutate()}
      className="rounded-lg bg-wood px-4 py-2.5 font-bold text-white disabled:opacity-60"
    >
      ログアウトする
    </button>
  );
}
