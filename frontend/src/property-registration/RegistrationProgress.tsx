import { House } from "lucide-react";
import { focusOnShow } from "./focus-on-show";

/** 登録を送っている間の画面。動きを減らす設定なら、帯を流さずに止めて出す。 */
export function RegistrationProgress() {
  return (
    <div className="grid justify-items-center gap-6 rounded-2xl bg-panel px-4 py-16 text-center">
      <House aria-hidden="true" className="size-12 text-accent" />
      <h1
        ref={focusOnShow}
        tabIndex={-1}
        className="font-bold text-2xl outline-none"
      >
        物件を登録しています
      </h1>
      <div className="h-1.5 w-full max-w-64 overflow-hidden rounded-full bg-field">
        <div className="h-full w-1/3 animate-sweep rounded-full bg-accent motion-reduce:w-full motion-reduce:animate-none" />
      </div>
    </div>
  );
}
