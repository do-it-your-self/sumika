import { expect, test } from "vitest";
import { DEFAULT_PEN } from "../../src/handwriting/pen";
import type { Stroke } from "../../src/handwriting/strokes";
import {
  BLANK_PAPER,
  changePaper,
  type PaperAction,
  type PaperHistory,
} from "../../src/memos/note-paper";

const IMAGE = { id: "a", x: 0.1, y: 0.1, width: 0.5, ratio: 1, data: "AAAA" };
const FIRST: Stroke = [[0, 0]];
const SECOND: Stroke = [[1, 1]];

function run(...actions: PaperAction[]): PaperHistory {
  return actions.reduce(changePaper, BLANK_PAPER);
}

const write = (...lines: Stroke[]): PaperAction => ({
  type: "write",
  lines,
  pen: DEFAULT_PEN,
});

test("書いている途中の点は、戻る先を増やさない", () => {
  const history = run(write(FIRST), write([...FIRST, [0.5, 0.5]]));

  expect(history.past).toHaveLength(1);
  expect(history.present.strokes[0].points).toHaveLength(2);
});

test("戻った後に書くと、進む先は無くなる", () => {
  const history = run(
    write(FIRST),
    write(FIRST, SECOND),
    { type: "undo" },
    write(FIRST, [[2, 2]]),
  );

  expect(history.future).toEqual([]);
  expect(history.present.strokes.map(({ points }) => points)).toEqual([
    FIRST,
    [[2, 2]],
  ]);
});

test("画像を動かしてから戻ると、動かす前の所になる", () => {
  const history = run(
    { type: "paste", image: IMAGE },
    { type: "grab" },
    { type: "place", id: "a", place: { x: 0.3, y: 0.4, width: 0.5 } },
    { type: "place", id: "a", place: { x: 0.6, y: 0.7, width: 0.5 } },
    { type: "undo" },
  );

  expect(history.present.images).toEqual([IMAGE]);
});

test("何も無いときは、戻っても進んでも変わらない", () => {
  expect(run({ type: "undo" })).toBe(BLANK_PAPER);
  expect(run({ type: "redo" })).toBe(BLANK_PAPER);
});
