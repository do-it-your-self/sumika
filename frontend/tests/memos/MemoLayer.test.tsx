// @vitest-environment jsdom
import { EditorView } from "@codemirror/view";
import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { MemoDetail, NewMemo } from "../../src/api";
import { client } from "../../src/api/client.gen";
import type { Stroke } from "../../src/handwriting/strokes";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import { MemoLayer } from "../../src/memos/MemoLayer";
import { createQueryClient } from "../../src/query-client";
import { stubTextMeasurement } from "./stub-text-measurement";

stubTextMeasurement();

const VIEWPOINT = { x: 1, y: 1.5, z: 2, yaw: 0, pitch: 0 };
const MEMO: MemoDetail = {
  id: 5,
  strokes: [[[0, 0]]],
  text: "",
  note_strokes: [],
  viewpoint: VIEWPOINT,
  anchor: [1, 1, 0],
  object: {
    id: 3,
    label: { label_id: 1, name: "shelf", ja: "棚", kind: "object" },
  },
  created_at: "2026-01-01T00:00:00Z",
};

let surface: [number, number, number] | null;
let memos: MemoDetail[];
let sent: NewMemo[];
let isBroken: boolean;
let isBehindWall: boolean;

beforeEach(() => {
  surface = [1, 1, 0];
  memos = [];
  sent = [];
  isBroken = false;
  isBehindWall = false;
  vi.spyOn(window, "confirm").mockReturnValue(true);
  // jsdom は、大きさも、指を追うことも、canvas も持たない
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, 0, 200, 100),
  );
  Element.prototype.setPointerCapture = () => {};
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockReturnValue(
    "data:image/jpeg;base64,AAAA",
  );
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.method === "GET") return Response.json(memos);
      if (isBroken) return Response.json({}, { status: 500 });
      if (request.method === "DELETE")
        return new Response(null, { status: 204 });
      sent.push(await request.json());
      return Response.json(MEMO, { status: 201 });
    },
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function House({ circle = [] }: { circle?: Stroke[] }) {
  const [firstStrokes, setFirstStrokes] = useState<Stroke[]>();
  const [notePlace, setNotePlace] = useState<HTMLElement | null>(null);
  const [isNoteCollapsed, setIsNoteCollapsed] = useState(false);
  const [scene] = useState(
    () =>
      ({
        canvas: document.createElement("canvas"),
        viewpoint: VIEWPOINT,
        onDraw: (listener: () => void) => {
          listener();
          return () => {};
        },
        locate: () => ({ at: [0, 0], distance: 2 }),
        watchSight: (
          _point: unknown,
          _maxDistance: number,
          onChange: (isVisible: boolean) => void,
        ) => {
          onChange(!isBehindWall);
          return () => {};
        },
        findSurface: () => {
          if (!surface) return null;
          return { point: surface, splats: [[7, 0.6]] };
        },
        capture: () => document.createElement("canvas"),
      }) as unknown as SplatScene,
  );
  return (
    <>
      <button type="button" onClick={() => setFirstStrokes(circle)}>
        メモを書く
      </button>
      <MemoLayer
        propertyId={7}
        scene={scene}
        firstStrokes={firstStrokes}
        onDraftChange={() => {}}
        onWritingEnd={() => setFirstStrokes(undefined)}
        notePlace={notePlace}
        isNoteCollapsed={isNoteCollapsed}
        onExpandNote={() => setIsNoteCollapsed(false)}
      />
      <button type="button" onClick={() => setIsNoteCollapsed(true)}>
        チャットを広げる
      </button>
      <div ref={setNotePlace} />
    </>
  );
}

function openHouse(circle?: Stroke[]) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <House circle={circle} />
    </QueryClientProvider>,
  );
}

const button = (name: string) => screen.findByRole("button", { name });

/** ノートの打つ欄。読み込みを待つ。 */
async function editor(): Promise<EditorView> {
  const view = EditorView.findFromDOM(
    await screen.findByRole("textbox", { name: "メモ" }),
  );
  if (!view) throw new Error("打つ欄がありません");
  return view;
}

async function typeMemo(text: string) {
  fireEvent.click(await button("メモを書く"));
  const view = await editor();
  act(() => view.dispatch({ changes: { from: 0, insert: text } }));
}

/** 「手書き」に切り替えて、紙に線を 1 本引く。 */
async function drawInNote() {
  fireEvent.click(await button("メモを書く"));
  fireEvent.click(await button("手書きする"));
  const paper = screen.getByRole("img", { name: "ノートに手書きする所" });
  fireEvent.pointerDown(paper, { pointerId: 1, clientX: 100, clientY: 50 });
  fireEvent.pointerMove(paper, { pointerId: 1, clientX: 150, clientY: 75 });
  fireEvent.lostPointerCapture(paper, { pointerId: 1 });
}

test("囲んだ線から始めたメモは、何も書き足さなくても残せる", async () => {
  const circle: Stroke = [
    [0, 0],
    [0.1, 0.1],
  ];
  openHouse([circle]);
  fireEvent.click(await button("メモを書く"));
  fireEvent.click(await button("残す"));

  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0].strokes).toEqual([circle]);
});

test("何も書いていなければ、残せない", async () => {
  openHouse();
  fireEvent.click(await button("メモを書く"));

  expect((await button("残す")).hasAttribute("disabled")).toBe(true);
});

test("書いたメモを残すと、札が立つ。続けて押しても、残るのは 1 つ", async () => {
  openHouse();
  await typeMemo("網戸を確かめる");
  const save = await button("残す");
  // 1 回目で画面が変わる前に、2 回目が届く
  save.click();
  save.click();

  await button("棚のメモ");
  expect(sent).toEqual([
    {
      strokes: [],
      text: "網戸を確かめる",
      note_strokes: [],
      anchor: [1, 1, 0],
      splats: [[7, 0.6]],
      object_id: null,
      viewpoint: VIEWPOINT,
      thumbnail: "AAAA",
    },
  ]);
});

test("ノートに手書きした線は、紙の幅を 1 とした座標で残る", async () => {
  openHouse();
  await drawInNote();
  fireEvent.click(await button("残す"));

  await waitFor(() => expect(sent).toHaveLength(1));
  expect(sent[0].note_strokes).toEqual([
    [
      [0.5, 0.25],
      [0.75, 0.375],
    ],
  ]);
});

test("ノートの手書きは、1 本ずつ消せる", async () => {
  openHouse();
  await drawInNote();

  fireEvent.click(await button("1 本消す"));

  expect((await button("残す")).hasAttribute("disabled")).toBe(true);
});

test("家の写っていない所に書いたメモは、送らずに知らせる", async () => {
  surface = null;
  openHouse();
  await typeMemo("網戸");
  fireEvent.click(await button("残す"));

  expect((await screen.findByRole("alert")).textContent).toContain(
    "家が写っていない所です",
  );
  expect(sent).toEqual([]);
});

test("残せなかったときは、書いた文を消さずに知らせる", async () => {
  isBroken = true;
  openHouse();
  await typeMemo("網戸");
  fireEvent.click(await button("残す"));

  expect((await screen.findByRole("alert")).textContent).toContain(
    "メモを残せませんでした",
  );
  expect((await button("残す")).hasAttribute("disabled")).toBe(false);
  expect((await editor()).state.doc.toString()).toBe("網戸");
});

test("ノートを見出しだけにしても、書いたものは残り、押すと広がる", async () => {
  openHouse();
  await typeMemo("網戸");

  fireEvent.click(await button("チャットを広げる"));
  expect(screen.queryByRole("textbox", { name: "メモ" })).toBeNull();
  fireEvent.click(await button("メモを広げる"));

  expect((await editor()).state.doc.toString()).toBe("網戸");
});

test("札には、ノートの最初の行を出し、押すと全部を出す", async () => {
  memos = [{ ...MEMO, text: "## 窓\n- [x] 網戸を確かめた" }];
  openHouse();

  const tag = await button("棚のメモ");
  expect(tag.textContent).toBe("窓");

  fireEvent.click(tag);
  expect(tag.textContent).toContain("網戸を確かめた");
  expect(screen.getByRole("img", { name: "済み" })).toBeTruthy();
});

test("壁の向こうにあるメモの札は、出さない", async () => {
  memos = [MEMO];
  isBehindWall = true;
  openHouse();

  const tag = await screen.findByRole("button", {
    name: "棚のメモ",
    hidden: true,
  });
  expect(tag.closest("[hidden]")).not.toBeNull();
});

test("札を押して、メモを消せる", async () => {
  memos = [MEMO];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  fireEvent.click(await button("メモを消す"));

  await waitFor(() =>
    expect(screen.queryByRole("button", { name: "棚のメモ" })).toBeNull(),
  );
});
