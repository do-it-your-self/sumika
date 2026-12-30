const COLORS = ["#ffe566", "#ffa9c3", "#9ad6fa", "#b0e58f", "#ffb35e"];

/** メモの付箋の色。同じメモは、いつも同じ色にする。 */
export function stickyColorOf(memoId: number): string {
  return COLORS[memoId % COLORS.length];
}
