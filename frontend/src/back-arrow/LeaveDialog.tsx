import { type RefObject, useId } from "react";
import { Link } from "react-router";

interface LeaveDialogProps {
  ref: RefObject<HTMLDialogElement | null>;
  question: string;
  /** 移る先の URL。押したときに自分で移るなら、代わりに onLeave を渡す */
  to?: string;
  /** 移るボタンの名前。「ホームへ戻る」など */
  name: string;
  onLeave?: () => void;
  /** 入力を続けることにして、閉じたとき */
  onClose?: () => void;
}

/** 入力の途中でほかの画面へ移るときに、入力が消えてよいかを確かめるダイアログ。 */
export function LeaveDialog({
  ref,
  question,
  to,
  name,
  onLeave,
  onClose,
}: LeaveDialogProps) {
  const id = useId();
  const questionId = `${id}-question`;
  const effectId = `${id}-effect`;
  const leaveStyle =
    "rounded-lg bg-accent px-5 font-bold text-background leading-10";

  return (
    <dialog
      ref={ref}
      onClose={onClose}
      aria-labelledby={questionId}
      aria-describedby={effectId}
      className="m-auto w-[min(26rem,calc(100%-2rem))] rounded-2xl bg-panel text-foreground backdrop:bg-black/40"
    >
      <div className="grid gap-4 p-6">
        <h2 id={questionId} className="font-bold text-lg">
          {question}
        </h2>
        <p id={effectId}>入力した内容は消えます。</p>
        <div className="flex flex-wrap justify-end gap-3">
          <button
            type="button"
            onClick={() => ref.current?.close()}
            className="rounded-lg border border-line px-5 leading-10"
          >
            入力を続ける
          </button>
          {to && (
            <Link to={to} className={leaveStyle}>
              {name}
            </Link>
          )}
          {onLeave && (
            <button type="button" onClick={onLeave} className={leaveStyle}>
              {name}
            </button>
          )}
        </div>
      </div>
    </dialog>
  );
}
