import type { Viewpoint } from "../house-viewer/viewpoint";

export interface HouseToView {
  splatUrl: string;
  /** 最初に立つ位置と向き */
  start: Viewpoint;
}

/** 内見で見せる家。Splat の URL と、最初に立つ位置と向きは、ここだけで決める。 */
export function getHouseToView(): HouseToView {
  const splatUrl: string | undefined = import.meta.env.VITE_SPLAT_URL;
  const start: string | undefined = import.meta.env.VITE_START_VIEWPOINT;
  if (!splatUrl || !start) {
    throw new Error(
      "VITE_SPLAT_URL と VITE_START_VIEWPOINT を設定してください（.env.example を参照）",
    );
  }
  return { splatUrl, start: JSON.parse(start) };
}
