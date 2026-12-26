import {
  ArrowLeft,
  ChevronDown,
  LogOut,
  Settings,
  UserRound,
  X,
} from "lucide-react";
import { useRef, useState } from "react";
import { flushSync } from "react-dom";
import type { LoggedInUser } from "../authentication/cognito";
import { skipsLogin } from "../authentication/development-login";
import { useLogOut } from "../authentication/use-log-out";
import { LookSensitivityField } from "../look-sensitivity/LookSensitivityField";
import { focusOnShow } from "../property-registration/focus-on-show";
import { ViewingQualityField } from "../viewing-quality/ViewingQualityField";

const ITEM_STYLE =
  "flex w-full items-center gap-3 rounded-xl border border-line px-4 py-3 font-bold";

/** 押すと、だれがログインしているかと、プロフィール、設定、ログアウトのボタンを、ダイアログに出す。 */
export function MyPageButton({ user }: { user: LoggedInUser }) {
  const dialogRef = useRef<HTMLDialogElement>(null);
  const settingsRef = useRef<HTMLButtonElement>(null);
  const [isSetting, setIsSetting] = useState(false);
  const close = () => dialogRef.current?.close();
  // ログインを飛ばしているときは、ログインした人も、ログアウトするものも無い
  const canLogOut = !skipsLogin();

  return (
    <>
      <button
        type="button"
        aria-haspopup="dialog"
        onClick={() => {
          setIsSetting(false);
          dialogRef.current?.showModal();
        }}
        className="flex shrink-0 items-center gap-2 rounded-full border border-line bg-paper py-1 pr-3 pl-4 font-bold text-sm hover:border-wood"
      >
        <span className="grid size-7 place-items-center rounded-full bg-wood text-white">
          <UserRound aria-hidden="true" className="size-4" />
        </span>
        マイページ
        <ChevronDown aria-hidden="true" className="size-4" />
      </button>
      {/* biome-ignore lint/a11y/useKeyWithClickEvents: キーボードでは、Esc と「閉じる」で閉じられる */}
      <dialog
        ref={dialogRef}
        aria-label="マイページ"
        // 中身はすべて div の中にあるので、dialog そのものを押すのは、外を押したとき
        onClick={(event) => {
          if (event.target === event.currentTarget) close();
        }}
        className="m-auto w-[min(24rem,calc(100%-2rem))] rounded-2xl bg-white text-ink backdrop:bg-black/40"
      >
        <div className="grid gap-4 p-6">
          <div className="flex items-start justify-between gap-4">
            {isSetting && (
              <div className="-mt-2 -ml-2 flex items-center gap-1">
                <button
                  type="button"
                  aria-label="マイページに戻る"
                  // 押したボタンが消えるので、代わりにここを選んでおく
                  ref={focusOnShow}
                  onClick={() => {
                    flushSync(() => setIsSetting(false));
                    settingsRef.current?.focus();
                  }}
                  className="grid size-10 shrink-0 place-items-center rounded-full hover:bg-paper"
                >
                  <ArrowLeft aria-hidden="true" className="size-5" />
                </button>
                <h2 className="font-bold text-lg">設定</h2>
              </div>
            )}
            {!isSetting && (
              <div className="grid min-w-0 gap-1">
                <h2 className="font-bold text-lg">マイページ</h2>
                {canLogOut && (
                  <p className="wrap-anywhere text-ink/70 text-sm">
                    ログイン：{user.email}
                  </p>
                )}
              </div>
            )}
            <button
              type="button"
              aria-label="閉じる"
              onClick={close}
              className="-mt-2 -mr-2 grid size-10 shrink-0 place-items-center rounded-full hover:bg-paper"
            >
              <X aria-hidden="true" className="size-5" />
            </button>
          </div>
          {isSetting && (
            <div className="grid gap-8">
              <ViewingQualityField />
              <LookSensitivityField />
            </div>
          )}
          {!isSetting && (
            <div className="grid gap-2">
              <button
                type="button"
                disabled
                className={`${ITEM_STYLE} text-ink/60`}
              >
                <UserRound aria-hidden="true" className="size-5" />
                プロフィール
                <span className="ml-auto font-normal text-sm">準備中</span>
              </button>
              <button
                ref={settingsRef}
                type="button"
                onClick={() => setIsSetting(true)}
                className={`${ITEM_STYLE} hover:bg-paper`}
              >
                <Settings aria-hidden="true" className="size-5" />
                設定
              </button>
              {canLogOut && <LogOutButton />}
            </div>
          )}
        </div>
      </dialog>
    </>
  );
}

function LogOutButton() {
  const logout = useLogOut();

  return (
    <button
      type="button"
      disabled={logout.isPending}
      onClick={() => logout.mutate()}
      className={`${ITEM_STYLE} hover:bg-paper disabled:opacity-60`}
    >
      <LogOut aria-hidden="true" className="size-5" />
      ログアウト
    </button>
  );
}
