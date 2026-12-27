import { type Box, boxSplats, pickSplats } from "./pick-splats";
import type { ViewRange } from "./view-range";

export type PickRequest =
  | { kind: "house"; packedArray: Uint32Array; splatCount: number }
  /** 奥から順に並べた、全部の粒の番号 */
  | { kind: "order"; order: Uint32Array }
  | { kind: "pick"; range: ViewRange };

let boxes: Box[] = [];
let order: Uint32Array = new Uint32Array();

// 画面の動きを止めないように、別のスレッドで選ぶ
addEventListener("message", ({ data }: MessageEvent<PickRequest>) => {
  if (data.kind === "house") {
    boxes = boxSplats(data.packedArray, data.splatCount);
  } else if (data.kind === "order") {
    order = data.order;
  } else {
    const picked = pickSplats(order, boxes, data.range);
    postMessage(picked, { transfer: [picked.buffer] });
  }
});
