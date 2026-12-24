import type { Viewpoint } from "../house-viewer/viewpoint";

export interface HouseToView {
  /** API で使う、スキャンの名前 */
  scanKey: string;
  splatUrl: string;
  /** 最初に立つ位置と向き */
  start: Viewpoint;
}

/** 内見で見せる家。どの家を見せて、最初にどこに立つかは、ここだけで決める。 */
export function getHouseToView(): HouseToView {
  const scanKey: string | undefined = import.meta.env.VITE_SCAN_KEY;
  const splatUrl: string | undefined = import.meta.env.VITE_SPLAT_URL;
  const start: string | undefined = import.meta.env.VITE_START_VIEWPOINT;
  if (!scanKey || !splatUrl || !start) {
    throw new Error(
      "VITE_SCAN_KEY、VITE_SPLAT_URL、VITE_START_VIEWPOINT を設定してください（.env.example を参照）",
    );
  }
  return { scanKey, splatUrl, start: JSON.parse(start) };
}
