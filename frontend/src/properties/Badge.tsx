import type { ReactNode } from "react";

/** 物件に付ける、短いラベルのカプセル。 */
export function Badge({ children }: { children: ReactNode }) {
  return (
    <span className="rounded-full bg-accent/10 px-2.5 py-0.5 font-bold text-accent text-xs">
      {children}
    </span>
  );
}
