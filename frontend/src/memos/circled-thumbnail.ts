/** 囲んだ所を切り抜いた、メモのサムネイル。付箋、メモの一覧、ノートに同じ画像を出す。 */

import { boundsOf, INK, type Stroke, toPath } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";

const WIDTH = 480;
const HEIGHT = 360;
/** 囲みの外に残す余白。囲みの大きい方の辺との比 */
const MARGIN = 0.15;
/** 切り抜く高さの下限。画面の高さを 1 とする。小さい囲みを、ぼやけるほど拡大しない */
const MIN_HEIGHT = 0.25;
/** 画像の上の、黄色の線の太さ（px） */
const LINE_WIDTH = 6;

/** 今の画面から、囲みを中心に切り抜いた JPEG を作る。返すのは base64。 */
export function takeThumbnail(scene: SplatScene, strokes: Stroke[]): string {
  const { width, height } = scene.canvas;
  const screen = scene.capture(height, width);
  const picture = document.createElement("canvas");
  picture.width = WIDTH;
  picture.height = HEIGHT;
  const context = picture.getContext("2d");
  const area = cropAround(strokes, width / height);
  if (context) {
    // 線の座標は、画面の中央が 0 で、画面の高さが 1
    const left = width / 2 + area.left * height;
    const top = height / 2 + area.top * height;
    const cut = area.height * height;
    context.drawImage(
      screen,
      left,
      top,
      area.width * height,
      cut,
      0,
      0,
      WIDTH,
      HEIGHT,
    );
    const unit = HEIGHT / area.height;
    context.setTransform(unit, 0, 0, unit, -area.left * unit, -area.top * unit);
    context.lineWidth = LINE_WIDTH / unit;
    context.lineCap = "round";
    context.lineJoin = "round";
    context.strokeStyle = INK;
    context.stroke(new Path2D(toPath(strokes)));
  }
  const [, base64] = picture.toDataURL("image/jpeg", 0.85).split(",");
  return base64;
}

/**
 * 切り抜く四角。線の座標と同じ単位で、4:3。囲みが全部入り、画面からはみ出さない。
 * screenRatio は、画面の幅 ÷ 高さ
 */
export function cropAround(strokes: Stroke[], screenRatio: number) {
  const ink = boundsOf(strokes);
  const margin = Math.max(ink.width, ink.height) * MARGIN;
  const ratio = WIDTH / HEIGHT;
  let height = Math.max(
    ink.height + margin * 2,
    (ink.width + margin * 2) / ratio,
    MIN_HEIGHT,
  );
  height = Math.min(height, 1, screenRatio / ratio);
  const width = height * ratio;
  const left = ink.left + ink.width / 2 - width / 2;
  const top = ink.top + ink.height / 2 - height / 2;
  return {
    left: within(left, -screenRatio / 2, screenRatio / 2 - width),
    top: within(top, -0.5, 0.5 - height),
    width,
    height,
  };
}

function within(value: number, min: number, max: number): number {
  return Math.min(Math.max(value, min), max);
}
