/** 付箋の紙に書く、メモの中身。上から、囲んだ所の画像、文、貼った画像と手書きを並べる。 */

import type { QueryClient } from "@tanstack/react-query";
import type { MemoDetail, NoteStroke } from "../api";
import {
  getMemoImageOptions,
  getMemoPictureOptions,
  getMemoThumbnailOptions,
} from "../api/@tanstack/react-query.gen";
import { colorOf, widthOf } from "../handwriting/pen";
import { type Bounds, boundsOf, toPath } from "../handwriting/strokes";
import { STICKY_HEIGHT, STICKY_WIDTH } from "../house-viewer/sticky-size";
import { nameMemo } from "./memo-name";

/** 紙の画素数。目の前まで近づいても、文字がぼやけない */
const PAPER_WIDTH = 640;
const PAPER_HEIGHT = Math.round((PAPER_WIDTH * STICKY_HEIGHT) / STICKY_WIDTH);
const MARGIN = 40;
const GAP = 16;
const WIDTH = PAPER_WIDTH - MARGIN * 2;
/** 文や手書きもあるメモの、囲んだ所の画像の高さ */
const PICTURE_HEIGHT = 380;
/** 文もあるメモの、貼った画像と手書きの高さ */
const DRAWINGS_HEIGHT = 180;
const FONT_SIZE = 46;
const LINE_HEIGHT = 64;
/** 手書きの線の太さの下限。細い線も、縮めて見えなくならないようにする */
const MIN_LINE_WIDTH = 5;
const INK = "#1c1b1a";

/** 中身を、透明な紙に描く。読めない画像は、描かずに空けておく。 */
export async function drawStickyFace(
  memo: MemoDetail,
  queryClient: QueryClient,
): Promise<HTMLCanvasElement> {
  const face = document.createElement("canvas");
  face.width = PAPER_WIDTH;
  face.height = PAPER_HEIGHT;
  const context = face.getContext("2d");
  if (!context) return face;

  const [picture, ...images] = await readPictures(memo, queryClient);
  const paragraphs = toParagraphs(memo);
  const drawings = images.map((image) => (box: Bounds) => {
    if (image) drawPicture(context, image, box);
  });
  if (memo.note_strokes.length > 0) {
    drawings.push((box) => drawHandwriting(context, memo.note_strokes, box));
  }

  let top = MARGIN;
  let bottom = PAPER_HEIGHT - MARGIN;
  if (picture) {
    let height = PICTURE_HEIGHT;
    if (paragraphs.length + drawings.length === 0) height = bottom - top;
    drawPicture(context, picture, { left: MARGIN, top, width: WIDTH, height });
    top += height + GAP;
  }
  if (drawings.length > 0) {
    let height = DRAWINGS_HEIGHT;
    if (paragraphs.length === 0) height = bottom - top;
    const width = (WIDTH + GAP) / drawings.length - GAP;
    for (const [i, draw] of drawings.entries()) {
      const left = MARGIN + (width + GAP) * i;
      draw({ left, top: bottom - height, width, height });
    }
    bottom -= height + GAP;
  }
  if (paragraphs.length > 0) {
    const room = Math.floor((bottom - top) / LINE_HEIGHT);
    await drawText(context, paragraphs, top, room);
  }
  return face;
}

/** 囲んだ所の画像と、貼った画像。読めなかったものは null */
function readPictures(
  { id, images, has_edited_picture }: MemoDetail,
  queryClient: QueryClient,
): Promise<(ImageBitmap | null)[]> {
  function readCircled(): Promise<Blob> {
    // AI が作った画像を残したメモは、作った方を出す
    if (has_edited_picture) {
      return queryClient.ensureQueryData(
        getMemoPictureOptions({ path: { memo_id: id, version: "edited" } }),
      );
    }
    return queryClient.ensureQueryData(
      getMemoThumbnailOptions({ path: { memo_id: id } }),
    );
  }
  const pasted = images.map((image) =>
    queryClient.ensureQueryData(
      getMemoImageOptions({ path: { memo_id: id, image_id: image.id } }),
    ),
  );
  return Promise.all(
    [readCircled(), ...pasted].map(async (reading) => {
      try {
        return await createImageBitmap(await reading);
      } catch {
        return null;
      }
    }),
  );
}

/** 呼び名と、Markdown の記号を外した文。空の行は詰める。 */
export function toParagraphs({
  object,
  text,
}: Pick<MemoDetail, "object" | "text">): string[] {
  const paragraphs = text
    .split("\n")
    .map((line) =>
      line
        .replace(/^#{1,6}\s+/, "")
        .replace(/^\s*[-*]\s+\[ \]\s+/, "☐ ")
        // 後ろに \uFE0E を付けて、色の付いた絵文字にしない
        .replace(/^\s*[-*]\s+\[[xX]\]\s+/, "☑\uFE0E ")
        .replace(/^\s*[-*]\s+/, "• ")
        .replace(/\*\*(.+?)\*\*/g, "$1")
        .trim(),
    )
    .filter((line) => line !== "");
  // 囲んだ物が分からないメモの呼び名は「メモ」だけなので、書かない
  if (object) paragraphs.unshift(nameMemo(object));
  return paragraphs;
}

/** 文を width に収まる行に分ける。room 行に入り切らない分は、「…」にする。 */
export function wrapLines(
  paragraphs: string[],
  room: number,
  width: number,
  measure: (text: string) => number,
): string[] {
  const lines = paragraphs.flatMap((paragraph) => {
    const wrapped = [""];
    for (const character of paragraph) {
      const last = wrapped.length - 1;
      if (measure(wrapped[last] + character) > width) wrapped.push(character);
      else wrapped[last] += character;
    }
    return wrapped;
  });
  if (lines.length <= room) return lines;
  const shown = lines.slice(0, room);
  let last = shown.pop() ?? "";
  while (last && measure(`${last}…`) > width) last = last.slice(0, -1);
  return [...shown, `${last}…`];
}

async function drawText(
  context: CanvasRenderingContext2D,
  paragraphs: string[],
  top: number,
  room: number,
): Promise<void> {
  const { fontFamily } = getComputedStyle(document.body);
  const font = `${FONT_SIZE}px ${fontFamily}`;
  // サイトのフォントは、使う文字の分だけ、後から読み込まれる
  await document.fonts.load(font, paragraphs.join(""));
  context.font = font;
  const lines = wrapLines(
    paragraphs,
    room,
    WIDTH,
    (text) => context.measureText(text).width,
  );
  for (let row = 0; row < room; row += 1) {
    const bottom = top + LINE_HEIGHT * (row + 1);
    // メモ帳の罫線
    context.fillStyle = "rgb(0 0 0 / 0.16)";
    context.fillRect(MARGIN, bottom - 3, WIDTH, 2);
    context.fillStyle = INK;
    context.fillText(lines[row] ?? "", MARGIN, bottom - 17);
  }
}

/** 画像の全体を、box の真ん中に収める。 */
function drawPicture(
  context: CanvasRenderingContext2D,
  picture: ImageBitmap,
  box: Bounds,
): void {
  const scale = Math.min(
    box.width / picture.width,
    box.height / picture.height,
  );
  const width = picture.width * scale;
  const height = picture.height * scale;
  const left = box.left + (box.width - width) / 2;
  const top = box.top + (box.height - height) / 2;
  context.drawImage(picture, left, top, width, height);
}

/** 手書きの線の、書いた所だけを、box の真ん中に収める。 */
function drawHandwriting(
  context: CanvasRenderingContext2D,
  strokes: NoteStroke[],
  box: Bounds,
): void {
  const ink = boundsOf(strokes.map(({ points }) => points));
  const margin = Math.max(...strokes.map(widthOf));
  const scale = Math.min(
    box.width / (ink.width + margin * 2),
    box.height / (ink.height + margin * 2),
  );
  context.save();
  context.translate(box.left + box.width / 2, box.top + box.height / 2);
  context.scale(scale, scale);
  context.translate(-ink.left - ink.width / 2, -ink.top - ink.height / 2);
  context.lineCap = "round";
  context.lineJoin = "round";
  for (const stroke of strokes) {
    // 黒いペンの currentColor は、画面に置いていない canvas では黒になる
    context.strokeStyle = colorOf(stroke);
    context.lineWidth = Math.max(widthOf(stroke), MIN_LINE_WIDTH / scale);
    context.stroke(new Path2D(toPath([stroke.points])));
  }
  context.restore();
}
