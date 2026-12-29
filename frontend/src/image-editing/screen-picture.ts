import { drawStrokes, type Stroke } from "../handwriting/strokes";
import type { SplatScene } from "../house-viewer/splat-scene";

/** 画像を作る AI が受け付ける大きさ。縦と横は STEP の倍数で、縦横比は MAX_RATIO 倍まで */
const STEP = 16;
const MAX_RATIO = 3;
const MIN_PIXELS = 655_360;
/** もっと大きくも作れるが、費用と時間が増える */
const MAX_PIXELS = 1536 * 1024;

export interface PictureSize {
  width: number;
  height: number;
}

/** 家の画面の画像。picture は、JPEG を Base64 にしたもの */
export interface ScreenPicture extends PictureSize {
  picture: string;
}

/** 作れる大きさのうち、縦横比が画面に一番近いもの。同じ近さなら、大きい方。 */
export function choosePictureSize(aspect: number): PictureSize {
  const wanted = Math.min(Math.max(aspect, 1 / MAX_RATIO), MAX_RATIO);
  let best: PictureSize = { width: 1024, height: 1024 };
  let smallestGap = Number.POSITIVE_INFINITY;
  for (let height = STEP; height ** 2 * wanted <= MAX_PIXELS; height += STEP) {
    const width = Math.round((height * wanted) / STEP) * STEP;
    const pixels = width * height;
    if (pixels < MIN_PIXELS || pixels > MAX_PIXELS) continue;
    const ratio = width / height;
    if (ratio > MAX_RATIO || ratio < 1 / MAX_RATIO) continue;
    const gap = Math.abs(Math.log(ratio / wanted));
    if (gap > smallestGap) continue;
    smallestGap = gap;
    best = { width, height };
  }
  return best;
}

/** 今の家の画面を、作る画像と同じ大きさで取り込む。 */
export function captureScreen(scene: SplatScene): ScreenPicture {
  const { clientWidth, clientHeight } = scene.canvas;
  const size = choosePictureSize(clientWidth / clientHeight);
  const drawn = scene.capture(size.height, size.width);
  return { ...size, picture: toBase64(drawn, "image/jpeg") };
}

/** 囲んだ線だけを、透明な所に描いた PNG。 */
export function drawMarkup(
  { width, height }: PictureSize,
  strokes: Stroke[],
): string {
  const markup = document.createElement("canvas");
  markup.width = width;
  markup.height = height;
  drawStrokes(markup, strokes);
  return toBase64(markup, "image/png");
}

function toBase64(picture: HTMLCanvasElement, type: string): string {
  const [, base64] = picture.toDataURL(type, 0.9).split(",");
  return base64;
}
