import type { ReactNode } from "react";

/** 入力欄の、角の丸い枠。中に、文を書く所とボタンを並べる */
export const COMPOSER_BOX =
  "flex items-end gap-1 rounded-[28px] border border-line bg-panel py-1.5 pr-1.5 pl-5 outline-accent focus-within:outline-2";

/** 枠の中の、文を書く所。文字が 16px より小さいと、iPhone では、押したときに画面が拡大される */
export const COMPOSER_TEXT =
  "field-sizing-content max-h-40 min-w-0 flex-1 resize-none self-center bg-transparent py-2 text-base outline-none placeholder:text-foreground/60";

/** 枠の右端の、丸い送信ボタン。送れないときは薄くする */
export const COMPOSER_SEND =
  "grid size-10 shrink-0 place-items-center rounded-full bg-accent text-background disabled:bg-field disabled:text-foreground/40";

interface ComposerTrayProps {
  children: ReactNode;
  className?: string;
}

/**
 * 入力欄を載せる、上の 2 つの角だけが丸い台。上辺の線で、上の会話と区切る。
 * 置いた枠の左右の端まで広げ、左右の線を 1px 外に出す。枠で横のはみ出しを切れば、その線は見えない。
 * 下の角は、置いた枠の丸い角で切る。
 */
export function ComposerTray({ children, className = "" }: ComposerTrayProps) {
  return (
    <div
      className={`-mx-px rounded-t-[24px] border border-line border-b-0 bg-panel p-2.5 ${className}`}
    >
      {children}
    </div>
  );
}
