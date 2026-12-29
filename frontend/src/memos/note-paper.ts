/** ノートの紙の上の手書きの線と画像を、戻したり進めたりできる形で持つ。打った文字は持たない。 */

import type { NoteImage, NoteStroke } from "../api";
import type { Pen } from "../handwriting/pen";
import type { Stroke } from "../handwriting/strokes";

/** 1 つのメモに貼れる画像の数。API の上限と同じ */
export const MAX_IMAGES = 5;

/** 紙に貼った画像。中身（base64 の JPEG）も、ノートが開いている間は持つ */
export type PastedImage = Omit<NoteImage, "data"> & { data: string };

export interface Paper {
  strokes: NoteStroke[];
  images: PastedImage[];
}

export interface PaperHistory {
  past: Paper[];
  present: Paper;
  future: Paper[];
}

export const BLANK_PAPER: PaperHistory = {
  past: [],
  present: { strokes: [], images: [] },
  future: [],
};

/** 画像の置き場所と大きさ */
export type Place = Pick<PastedImage, "x" | "y" | "width">;

export type PaperAction =
  // lines は、いま書いている線を含む、すべての線の点
  | { type: "write"; lines: Stroke[]; pen: Pen }
  | { type: "paste"; image: PastedImage }
  // 画像を動かし始める前に 1 回。戻ると、動かす前になる
  | { type: "grab" }
  | { type: "place"; id: string; place: Place }
  | { type: "remove"; id: string }
  | { type: "undo" }
  | { type: "redo" };

export function changePaper(
  history: PaperHistory,
  action: PaperAction,
): PaperHistory {
  const { past, present, future } = history;
  switch (action.type) {
    case "write":
      return write(history, action.lines, action.pen);
    case "paste":
      return record(history, {
        ...present,
        images: [...present.images, action.image],
      });
    case "grab":
      return record(history, present);
    case "place": {
      const images = present.images.map((image) => {
        if (image.id !== action.id) return image;
        return { ...image, ...action.place };
      });
      return { ...history, present: { ...present, images } };
    }
    case "remove":
      return record(history, {
        ...present,
        images: present.images.filter(({ id }) => id !== action.id),
      });
    case "undo": {
      const before = past.at(-1);
      if (!before) return history;
      return {
        past: past.slice(0, -1),
        present: before,
        future: [present, ...future],
      };
    }
    case "redo": {
      const [after, ...rest] = future;
      if (!after) return history;
      return { past: [...past, present], present: after, future: rest };
    }
  }
}

/** 今の姿を戻る先に残して、次の姿にする。 */
function record(history: PaperHistory, next: Paper): PaperHistory {
  return {
    past: [...history.past, history.present],
    present: next,
    future: [],
  };
}

function write(history: PaperHistory, lines: Stroke[], pen: Pen): PaperHistory {
  const { present } = history;
  const points = lines[lines.length - 1];
  // 線の書き始め。戻ると、この線が 1 本消える
  if (lines.length > present.strokes.length) {
    const strokes = [...present.strokes, { points, ...pen }];
    return record(history, { ...present, strokes });
  }
  const writing = present.strokes[present.strokes.length - 1];
  const strokes = [...present.strokes.slice(0, -1), { ...writing, points }];
  return { ...history, present: { ...present, strokes } };
}
