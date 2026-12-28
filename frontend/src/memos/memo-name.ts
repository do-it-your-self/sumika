import type { MemoObject } from "../api";

/** 札に出す、ノートの最初の行。行の頭の記号と太字の記号は外す。何も書いていなければ空 */
export function firstLineOf(text: string): string {
  const line = text.split("\n").find((one) => one.trim()) ?? "";
  const words = line
    .replace(/^\s*(#{1,6}|[-*](\s+\[[ xX]\])?|\d+\.)\s+/, "")
    .replaceAll("**", "")
    .trim();
  // 記号だけを書いたメモは、記号のまま出す
  return words || line.trim();
}

/** 書いた物から付けた、メモの呼び名。 */
export function nameMemo(object: MemoObject | null): string {
  if (!object) return "メモ";
  return `${object.label.ja}のメモ`;
}
