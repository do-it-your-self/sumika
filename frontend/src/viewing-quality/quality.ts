/** 内見の品質。アカウントに保存する値なので、変えると、前に選んだ人は既定に戻る */
export type ViewingQuality = "low" | "medium" | "high";

/** 品質ごとの、描く粒の数の上限 */
export const MAX_SPLATS: Record<ViewingQuality, number> = {
  low: 300_000,
  medium: 1_000_000,
  high: 3_000_000,
};

/** 選べる品質と、画面での名前 */
export const QUALITIES: { value: ViewingQuality; label: string }[] = [
  { value: "low", label: "低" },
  { value: "medium", label: "中" },
  { value: "high", label: "高" },
];

/** 何も選んでいないときの品質 */
export const DEFAULT_QUALITY: ViewingQuality = "medium";

/** 保存してあった値を品質にする。無いか、知らない値なら、既定にする。 */
export function toQuality(saved: string | null | undefined): ViewingQuality {
  if (saved && Object.hasOwn(MAX_SPLATS, saved)) return saved as ViewingQuality;
  return DEFAULT_QUALITY;
}
