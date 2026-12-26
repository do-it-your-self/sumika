import type { RefObject } from "react";
import { Link } from "react-router";

/** 入力の途中で登録をやめるときに、入力が消えてよいかを確かめるダイアログ。 */
export function LeaveDialog({
  ref,
}: {
  ref: RefObject<HTMLDialogElement | null>;
}) {
  return (
    <dialog
      ref={ref}
      aria-labelledby="leave-question"
      aria-describedby="leave-effect"
      className="m-auto w-[min(26rem,calc(100%-2rem))] rounded-2xl bg-panel text-foreground backdrop:bg-black/40"
    >
      <div className="grid gap-4 p-6">
        <h2 id="leave-question" className="font-bold text-lg">
          登録をやめて、ホームへ戻りますか？
        </h2>
        <p id="leave-effect">入力した内容は消えます。</p>
        <div className="flex flex-wrap justify-end gap-3">
          <button
            type="button"
            onClick={() => ref.current?.close()}
            className="rounded-lg border border-line px-5 leading-10"
          >
            入力を続ける
          </button>
          <Link
            to="/"
            className="rounded-lg bg-accent px-5 font-bold text-background leading-10"
          >
            ホームへ戻る
          </Link>
        </div>
      </div>
    </dialog>
  );
}
