import type { MemoObject } from "../api";

/** 書いた物から付けた、メモの呼び名。 */
export function nameMemo(object: MemoObject | null): string {
  if (!object) return "メモ";
  return `${object.label.ja}のメモ`;
}
