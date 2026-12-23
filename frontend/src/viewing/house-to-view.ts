import type { Viewpoint } from "../house-viewer/viewpoint";

export interface HouseToView {
  splatUrl: string;
  /** 最初に立つ位置と向き */
  start: Viewpoint;
}

// 開始位置と目の高さは仮の値で、今のスキャンの 1 階に合わせてある

/** 目の高さ。床（y = -1.83）から 1.5 m */
const EYE_LEVEL = -0.33;
/** ダイニングの端から、リビングを見渡す */
const START: Viewpoint = { x: -2.77, y: EYE_LEVEL, z: 2.95, yaw: 0, pitch: 0 };

/** 内見で見せる家。Splat の URL と開始位置は、ここだけで決める。 */
export function getHouseToView(): HouseToView {
  const splatUrl: string | undefined = import.meta.env.VITE_SPLAT_URL;
  if (!splatUrl) {
    throw new Error("VITE_SPLAT_URL がありません（.env.example を参照）");
  }
  return { splatUrl, start: START };
}
