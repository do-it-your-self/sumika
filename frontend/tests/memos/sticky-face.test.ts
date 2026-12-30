import { expect, test } from "vitest";
import { toParagraphs, wrapLines } from "../../src/memos/sticky-face";

const SHELF = {
  id: 3,
  label: { label_id: 1, name: "shelf", ja: "棚", kind: "object" },
} as const;

test("付箋には、呼び名と、Markdown の記号を外した文を書く", () => {
  const text =
    "## 窓\n\n- [x] 網戸を**確かめた**\n- [ ] 鍵\n- 結露\n1. 幅を測る";

  expect(toParagraphs({ object: SHELF, text })).toEqual([
    "棚のメモ",
    "窓",
    "☑\uFE0E 網戸を確かめた",
    "☐ 鍵",
    "• 結露",
    "1. 幅を測る",
  ]);
});

test("囲んだ物が分からず、文も無いメモには、何も書かない", () => {
  expect(toParagraphs({ object: null, text: "" })).toEqual([]);
});

/** 1 文字の幅を 1 とする */
const wrap = (paragraphs: string[], room: number) =>
  wrapLines(paragraphs, room, 5, (text) => [...text].length);

test("紙の幅で折り返し、入り切らない分は「…」にする", () => {
  expect(wrap(["網戸を確かめる", "鍵"], 4)).toEqual([
    "網戸を確か",
    "める",
    "鍵",
  ]);
  expect(wrap(["網戸を確かめる", "鍵"], 2)).toEqual(["網戸を確か", "める…"]);
  expect(wrap(["網戸を確かめる", "鍵"], 1)).toEqual(["網戸を確…"]);
});
