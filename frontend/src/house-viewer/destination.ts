import type { Viewpoint } from "./viewpoint";

/** 家の中の移る先と、着いたときに光らせる物。 */
export interface Destination {
  viewpoint: Viewpoint;
  /** 光らせる物の、粒の番号 */
  splats: number[];
}
