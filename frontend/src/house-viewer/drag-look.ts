import { look, type Viewpoint } from "./viewpoint";

interface Drag {
  /** 動いた量（px） */
  movedX: number;
  movedY: number;
  pointerType: string;
}

/**
 * ドラッグで向きを変えた視点。指では、動かした方へ顔を向ける。
 * マウスとペンでは、つかんだ景色が、動かした方へ付いてくる。
 */
export function lookByDrag(
  from: Viewpoint,
  { movedX, movedY, pointerType }: Drag,
  radiansPerPixel: number,
): Viewpoint {
  let turn = radiansPerPixel;
  if (pointerType === "touch") turn = -radiansPerPixel;
  return look(from, movedX * turn, movedY * turn);
}
