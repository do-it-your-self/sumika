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
import type { CircledPlace, MemoDetail, NewMemo } from "../../src/api";
import { client } from "../../src/api/client.gen";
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
  images: [],
  viewpoint: VIEWPOINT,
  anchor: [1, 1, 0],
  object: {
    id: 3,
    label: { label_id: 1, name: "shelf", ja: "棚", kind: "object" },
  },
  has_edited_picture: false,
  created_at: "2026-01-01T00:00:00Z",
};
const CIRCLED: CircledPlace = {
  line: [
    [0, 0],
    [0.1, 0.1],
  ],
  object: { object_id: 3, name: "棚" },
};

/** 家を描く canvas */
const HOUSE_CANVAS = document.createElement("canvas");

let surface: [number, number, number] | null;
let memos: MemoDetail[];
let sent: NewMemo[];
/** 書き直しで送ったもの */
let rewritten: { path: string; body: unknown }[];
let deleted: string[];
let isBroken: boolean;
let isBehindWall: boolean;
/** 作る返事を、呼ぶまで届けない */
let holdCreation: boolean;
let finishCreation: () => void;
/** 今の視点と、描き直しを待っているもの */
let viewpoint: typeof VIEWPOINT;
/** 目からメモまでの距離（m） */
let distance: number;
const drawListeners = new Set<() => void>();

beforeEach(() => {
  viewpoint = VIEWPOINT;
  distance = 2;
  drawListeners.clear();
  surface = [1, 1, 0];
  memos = [];
  sent = [];
  rewritten = [];
  deleted = [];
  isBroken = false;
  isBehindWall = false;
  holdCreation = false;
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
  // jsdom は、画面の上の要素も、受け取った画像の URL も持たない
  document.elementFromPoint = () => null;
  URL.createObjectURL = () => "blob:memo";
  URL.revokeObjectURL = () => {};
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      const { pathname } = new URL(request.url);
      if (request.method === "GET") {
        if (pathname.endsWith("/memos")) return Response.json(memos);
        return new Response("絵", {
          headers: { "Content-Type": "image/jpeg" },
        });
      }
      if (isBroken) return Response.json({}, { status: 500 });
      if (request.method === "DELETE") {
        deleted.push(pathname);
        return new Response(null, { status: 204 });
      }
      if (request.method === "PUT") {
        const body = await request.json();
        rewritten.push({ path: pathname, body });
        return Response.json({ ...MEMO, ...body });
      }
      sent.push(await request.json());
      if (holdCreation) {
        await new Promise<void>((resolve) => {
          finishCreation = resolve;
        });
      }
      return Response.json(MEMO, { status: 201 });
    },
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

function House() {
  const [circled, setCircled] = useState<CircledPlace>();
  const [openedId, setOpenedId] = useState<number>();
  const [notePlace, setNotePlace] = useState<HTMLElement | null>(null);
  const [isNoteCollapsed, setIsNoteCollapsed] = useState(false);
  const [isNoteWide, setIsNoteWide] = useState(false);
  const [scene] = useState(
    () =>
      ({
        canvas: HOUSE_CANVAS,
        get viewpoint() {
          return viewpoint;
        },
        onDraw: (listener: () => void) => {
          drawListeners.add(listener);
          listener();
          return () => drawListeners.delete(listener);
        },
        locate: () => ({ at: [0, 0], distance }),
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
  function closeNote() {
    setCircled(undefined);
    setOpenedId(undefined);
  }
  return (
    <>
      {/* 内見の画面で、囲みの「メモを残す」を押すと、ノートが出る */}
      <button type="button" onClick={() => setCircled(CIRCLED)}>
        メモを書く
      </button>
      <MemoLayer
        propertyId={7}
        scene={scene}
        circled={circled}
        openedId={openedId}
        onOpen={setOpenedId}
        onClose={closeNote}
        onDeleted={closeNote}
        onUnsavedChange={() => {}}
        panel={{
          place: notePlace,
          isCollapsed: isNoteCollapsed,
          isWide: isNoteWide,
          onExpand: () => setIsNoteCollapsed(false),
          onToggleWide: () => setIsNoteWide(!isNoteWide),
        }}
      />
      {/* 内見の画面で、ツールバーのペンをもう一度押すと、ノートが消える */}
      <button type="button" onClick={closeNote}>
        ペンをやめる
      </button>
      <button type="button" onClick={() => setIsNoteCollapsed(true)}>
        チャットを広げる
      </button>
      <div ref={setNotePlace} />
    </>
  );
}

function openHouse() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <House />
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

/** 線を 1 本引く。 */
function draw(paper: HTMLElement) {
  fireEvent.pointerDown(paper, { pointerId: 1, clientX: 100, clientY: 50 });
  fireEvent.pointerMove(paper, { pointerId: 1, clientX: 150, clientY: 75 });
  fireEvent.lostPointerCapture(paper, { pointerId: 1 });
}

/** jsdom は画像を開けないので、横長の画像が開けたことにする。 */
function stubImageReading() {
  vi.stubGlobal("createImageBitmap", async () => ({
    width: 400,
    height: 200,
    close: () => {},
  }));
  // 同じ canvas の偽物を、サムネイルに囲みの線を描くところでも使う
  vi.stubGlobal("Path2D", class {});
  vi.mocked(HTMLCanvasElement.prototype.getContext).mockReturnValue({
    fillRect: () => {},
    drawImage: () => {},
    setTransform: () => {},
    stroke: () => {},
  } as unknown as CanvasRenderingContext2D);
}

async function pasteImage() {
  fireEvent.click(await button("メモを書く"));
  await editor();
  const file = new File(["x"], "kitchen.png", { type: "image/png" });
  fireEvent.paste(screen.getByRole("region", { name: "メモのノート" }), {
    clipboardData: { files: [file] },
  });
}

/** 「手書き」に切り替えて、紙に線を 1 本引く。 */
async function drawInNote() {
  fireEvent.click(await button("メモを書く"));
  fireEvent.click(await button("手書きする"));
  draw(screen.getByRole("img", { name: "ノートに手書きする所" }));
}

/** 自動で残るのを待つ時間。打つ手が止まってから 0.8 秒で残し始める */
const AUTO_SAVE = { timeout: 3000 };
const mark = (name: string) => screen.findByRole("img", { name }, AUTO_SAVE);

test("打つ手が止まると、自動で残して、チェックを出す", async () => {
  openHouse();
  await typeMemo("網戸を確かめる");

  await mark("残しました");
  expect(sent).toEqual([
    {
      strokes: [CIRCLED.line],
      text: "網戸を確かめる",
      note_strokes: [],
      images: [],
      anchor: [1, 1, 0],
      splats: [[7, 0.6]],
      object_id: 3,
      viewpoint: VIEWPOINT,
      thumbnail: "AAAA",
    },
  ]);
});

test("残した後に打ち足すと、同じメモを書き直す", async () => {
  openHouse();
  await typeMemo("網戸");
  await mark("残しました");

  const view = await editor();
  act(() => view.dispatch({ changes: { from: 2, insert: "を確かめる" } }));

  await waitFor(() => expect(rewritten).toHaveLength(1), AUTO_SAVE);
  expect(rewritten[0]).toEqual({
    path: "/api/memos/5/note",
    body: { text: "網戸を確かめる", note_strokes: [], images: [] },
  });
  expect(sent).toHaveLength(1);
});

test("作っている間に打ち足しても、メモは 1 つだけ作り、後から書き直す", async () => {
  holdCreation = true;
  openHouse();
  await typeMemo("網戸");
  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);

  const view = await editor();
  act(() => view.dispatch({ changes: { from: 2, insert: "を確かめる" } }));
  // 次の保存を待つ時間が過ぎても、2 つ目は作らない
  await new Promise((resolve) => setTimeout(resolve, 1200));
  expect(sent).toHaveLength(1);
  act(() => finishCreation());

  await waitFor(() => expect(rewritten).toHaveLength(1), AUTO_SAVE);
  expect(sent).toHaveLength(1);
});

test("待っている途中でペンをやめても、残す", async () => {
  openHouse();
  await typeMemo("網戸");

  fireEvent.click(await button("ペンをやめる"));

  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);
});

test("何も書かなければ、待っても、ペンをやめても、残さない", async () => {
  openHouse();
  fireEvent.click(await button("メモを書く"));
  await editor();
  // 自動で残し始める 0.8 秒より長く待つ
  await new Promise((resolve) => setTimeout(resolve, 1200));
  expect(sent).toEqual([]);

  fireEvent.click(await button("ペンをやめる"));

  await new Promise((resolve) => setTimeout(resolve, 100));
  expect(sent).toEqual([]);
});

test("ノートに手書きした線は、広げる前の紙の幅を 1 とした座標で残る", async () => {
  openHouse();
  await drawInNote();

  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);
  expect(sent[0].note_strokes).toEqual([
    {
      points: [
        [0.2841, 0.142],
        [0.4261, 0.2131],
      ],
      color: "black",
      width: "medium",
    },
  ]);
});

test("紙の幅より右に書いた線があると、紙はその幅を保つ", async () => {
  openHouse();
  fireEvent.click(await button("メモを書く"));
  fireEvent.click(await button("手書きする"));
  const ink = screen.getByRole("img", { name: "ノートに手書きする所" });

  fireEvent.pointerDown(ink, { pointerId: 1, clientX: 100, clientY: 50 });
  fireEvent.pointerMove(ink, { pointerId: 1, clientX: 704, clientY: 50 });

  // 手書きの面を包む枠の、外側が紙
  expect(ink.parentElement?.parentElement?.style.minWidth).toBe("704px");
});

test("手書きを消して何も無くなると、残したメモも消す", async () => {
  openHouse();
  await drawInNote();
  await mark("残しました");

  fireEvent.click(await button("戻る"));

  await waitFor(() => expect(deleted).toEqual(["/api/memos/5"]), AUTO_SAVE);
});

test("残せなかったら、手で残すボタンと × を出し、押すと残る", async () => {
  isBroken = true;
  openHouse();
  await typeMemo("網戸");
  await mark("残せませんでした");

  isBroken = false;
  fireEvent.click(await button("残す"));

  await mark("残しました");
  expect(screen.queryByRole("button", { name: "残す" })).toBeNull();
  expect((await editor()).state.doc.toString()).toBe("網戸");
});

test("残せていないままペンをやめたら、後から送り直さない", async () => {
  isBroken = true;
  openHouse();
  await typeMemo("網戸");
  await mark("残せませんでした");

  isBroken = false;
  fireEvent.click(await button("ペンをやめる"));

  await new Promise((resolve) => setTimeout(resolve, 100));
  expect(sent).toEqual([]);
});

test("家の写っていない所では、送らずに理由を出す", async () => {
  surface = null;
  openHouse();
  await typeMemo("網戸");

  expect(
    (await screen.findByRole("alert", {}, AUTO_SAVE)).textContent,
  ).toContain("家が写っていない所です");
  expect(sent).toEqual([]);
});

test("ノートは、横に広げたり戻したりできる", async () => {
  openHouse();
  fireEvent.click(await button("メモを書く"));
  const widen = await button("横に広げる");
  expect(widen.ariaPressed).toBe("false");

  fireEvent.click(widen);

  expect((await button("横に広げる")).ariaPressed).toBe("true");
});

const OUTSIDE = "メモの外を押して閉じる";

test("横に広げていなければ、ノートの外を押すと閉じて、打った分は残る", async () => {
  openHouse();
  await typeMemo("網戸");

  fireEvent.click(await button(OUTSIDE));

  expect(screen.queryByRole("textbox", { name: "メモ" })).toBeNull();
  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);
  expect(sent[0].text).toBe("網戸");
});

test("横に広げている間は、ノートの外を押して閉じられない", async () => {
  openHouse();
  await typeMemo("網戸");

  fireEvent.click(await button("横に広げる"));

  expect(screen.queryByRole("button", { name: OUTSIDE })).toBeNull();
  expect((await editor()).state.doc.toString()).toBe("網戸");
});

test("札から開いたメモも、ノートの外を押すと閉じる", async () => {
  memos = [{ ...MEMO, text: "網戸" }];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  await editor();

  fireEvent.click(await button(OUTSIDE));

  expect(screen.queryByRole("textbox", { name: "メモ" })).toBeNull();
  await button("棚のメモ");
});

test("ノートを見出しだけにしても、書いたものは残り、押すと広がる", async () => {
  openHouse();
  await typeMemo("網戸");

  fireEvent.click(await button("チャットを広げる"));
  expect(screen.queryByRole("textbox", { name: "メモ" })).toBeNull();
  fireEvent.click(await button("メモを広げる"));

  expect((await editor()).state.doc.toString()).toBe("網戸");
});

test("札には囲んだ所の画像とノートの最初の行を出し、押すとノートに開く", async () => {
  memos = [{ ...MEMO, text: "## 窓\n- [x] 網戸を確かめた" }];
  openHouse();

  const tag = await button("棚のメモ");
  expect(tag.textContent).toBe("窓");
  expect(tag.querySelector("img")?.getAttribute("alt")).toBe("囲んだ所");

  fireEvent.click(tag);
  expect((await editor()).state.doc.toString()).toBe(
    "## 窓\n- [x] 網戸を確かめた",
  );
  // 開いている間は、札を出さない
  expect(screen.queryByRole("button", { name: "棚のメモ" })).toBeNull();
});

test("画像を変えたメモの札を押すと、作った画像と元の画像を見られる", async () => {
  memos = [{ ...MEMO, text: "壁を白く", has_edited_picture: true }];
  const read: string[] = [];
  const { fetch: answer } = client.getConfig();
  client.setConfig({
    fetch: async (input, init) => {
      const { pathname } = new URL((input as Request).url);
      if (!pathname.includes("/pictures/"))
        return answer?.(input, init) as never;
      read.push(pathname);
      return new Response("絵", { headers: { "Content-Type": "image/jpeg" } });
    },
  });
  URL.createObjectURL = () => "blob:memo";
  URL.revokeObjectURL = () => {};
  openHouse();
  const tag = await button("棚のメモ");
  expect(tag.textContent).toBe("壁を白く");
  expect(read).toEqual([]);

  fireEvent.click(tag);
  await screen.findByRole("img", { name: "AI が作ったイメージ" });
  fireEvent.click(await button("元の画像"));
  await screen.findByRole("img", { name: "元の画像" });
  await waitFor(() =>
    expect(read).toEqual([
      "/api/memos/5/pictures/edited",
      "/api/memos/5/pictures/original",
    ]),
  );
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

test("札を押して開いたノートで、メモを消せる", async () => {
  memos = [MEMO];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  fireEvent.click(await button("メモを消す"));

  await waitFor(() => expect(deleted).toEqual(["/api/memos/5"]));
  expect(screen.queryByRole("textbox", { name: "メモ" })).toBeNull();
  expect(screen.queryByRole("button", { name: "棚のメモ" })).toBeNull();
});

test("開いたメモに書き足すと、同じメモを書き直す", async () => {
  memos = [{ ...MEMO, text: "網戸" }];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  const view = await editor();

  act(() => view.dispatch({ changes: { from: 2, insert: "を確かめる" } }));

  await waitFor(() => expect(rewritten).toHaveLength(1), AUTO_SAVE);
  expect(rewritten[0]).toEqual({
    path: "/api/memos/5/note",
    body: { text: "網戸を確かめる", note_strokes: [], images: [] },
  });
  expect(sent).toEqual([]);
});

test("開いたメモは、打ち直す途中で空になっても消さない", async () => {
  memos = [{ ...MEMO, text: "網戸" }];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  const view = await editor();

  act(() => view.dispatch({ changes: { from: 0, to: 2 } }));
  await new Promise((resolve) => setTimeout(resolve, 1200));

  expect(deleted).toEqual([]);
  expect(rewritten).toEqual([]);
});

test("開いたメモに貼ってある画像は、ノートに出し、送り直さない", async () => {
  const place = { id: "a", x: 0.1, y: 0.2, width: 0.5, ratio: 1 };
  memos = [{ ...MEMO, images: [place] }];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  await screen.findByRole("img", { name: "貼った画像" });
  const view = await editor();

  act(() => view.dispatch({ changes: { from: 0, insert: "台所" } }));

  await waitFor(() => expect(rewritten).toHaveLength(1), AUTO_SAVE);
  expect(rewritten[0].body).toEqual({
    text: "台所",
    note_strokes: [],
    images: [place],
  });
});

test("マウスを捕まえて押すと、中央の点に重なる札のメモが開く", async () => {
  memos = [{ ...MEMO, text: "網戸" }];
  document.elementFromPoint = () =>
    document.querySelector("[data-memo-id] button");
  openHouse();
  await button("棚のメモ");

  // 捕まえていないマウスは、押した所の要素に届くので、中央の札は開かない
  fireEvent.pointerDown(window, { button: 0 });
  expect(screen.queryByRole("textbox", { name: "メモ" })).toBeNull();

  Object.defineProperty(document, "pointerLockElement", {
    configurable: true,
    get: () => HOUSE_CANVAS,
  });
  fireEvent.pointerDown(window, { button: 0 });

  expect((await editor()).state.doc.toString()).toBe("網戸");
  Reflect.deleteProperty(document, "pointerLockElement");
});

test("書いている間のノートには、囲んだ所の画像を出す", async () => {
  openHouse();
  fireEvent.click(await button("メモを書く"));

  const picture = await screen.findByRole("img", { name: "囲んだ所" });
  expect(picture.getAttribute("src")).toBe("data:image/jpeg;base64,AAAA");
  // まだ何も書いていないので、消すものが無い
  expect(screen.queryByRole("button", { name: "メモを消す" })).toBeNull();
});

test("書き始めたメモを消すと、残した分も消してノートを閉じる", async () => {
  openHouse();
  await typeMemo("網戸");
  await mark("残しました");

  fireEvent.click(await button("メモを消す"));

  await waitFor(() => expect(deleted).toEqual(["/api/memos/5"]));
  expect(screen.queryByRole("textbox", { name: "メモ" })).toBeNull();
  // 閉じるときに、送り直さない
  await new Promise((resolve) => setTimeout(resolve, 100));
  expect(sent).toHaveLength(1);
  expect(rewritten).toEqual([]);
});

test("道具で色と太さを選んでから書くと、その色と太さで残る", async () => {
  openHouse();
  fireEvent.click(await button("メモを書く"));
  fireEvent.click(await button("手書きする"));
  fireEvent.click(await button("赤"));
  fireEvent.click(await button("太い線"));
  draw(screen.getByRole("img", { name: "ノートに手書きする所" }));

  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);
  expect(sent[0].note_strokes).toMatchObject([
    { color: "red", width: "thick" },
  ]);
});

test("戻ると線が 1 本消え、進むと元に戻る", async () => {
  openHouse();
  await drawInNote();
  draw(screen.getByRole("img", { name: "ノートに手書きする所" }));
  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);
  expect(sent[0].note_strokes).toHaveLength(2);

  fireEvent.click(await button("戻る"));
  await waitFor(() => expect(rewritten).toHaveLength(1), AUTO_SAVE);
  fireEvent.click(await button("進む"));
  await waitFor(() => expect(rewritten).toHaveLength(2), AUTO_SAVE);

  expect(rewritten.map(({ body }) => body)).toMatchObject([
    { note_strokes: [{}] },
    { note_strokes: [{}, {}] },
  ]);
});

test("貼った画像は中身ごと残し、次の保存では中身を送らない", async () => {
  stubImageReading();
  openHouse();
  await pasteImage();

  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);
  const [image] = sent[0].images ?? [];
  expect(image).toEqual({
    id: expect.any(String),
    x: 0.1,
    y: 0.15,
    width: 0.7,
    ratio: 0.5,
    data: "AAAA",
  });

  const view = await editor();
  act(() => view.dispatch({ changes: { from: 0, insert: "台所" } }));
  await waitFor(() => expect(rewritten).toHaveLength(1), AUTO_SAVE);
  const { data, ...place } = image;
  expect(rewritten[0].body).toMatchObject({ images: [place] });
  expect(JSON.stringify(rewritten[0].body)).not.toContain(data);
});

test("画像を掴んで動かすと、動かした先で残る", async () => {
  stubImageReading();
  openHouse();
  await pasteImage();
  await waitFor(() => expect(sent).toHaveLength(1), AUTO_SAVE);

  const picture = screen.getByRole("img", { name: "貼った画像" });
  fireEvent.pointerDown(picture, { pointerId: 1, clientX: 10, clientY: 10 });
  fireEvent.pointerMove(picture, {
    pointerId: 1,
    clientX: 45.2,
    clientY: 80.4,
  });
  fireEvent.lostPointerCapture(picture, { pointerId: 1 });

  await waitFor(() => expect(rewritten).toHaveLength(1), AUTO_SAVE);
  const { images } = rewritten[0].body as { images: unknown[] };
  expect(images).toMatchObject([{ x: 0.2, y: 0.35, width: 0.7 }]);
});

test("貼った画像を消して何も無くなると、残したメモも消す", async () => {
  stubImageReading();
  openHouse();
  await pasteImage();
  await mark("残しました");

  fireEvent.click(await button("画像を消す"));

  await waitFor(() => expect(deleted).toEqual(["/api/memos/5"]), AUTO_SAVE);
});

test("開けない画像は、貼らずに知らせる", async () => {
  vi.stubGlobal("createImageBitmap", () => Promise.reject(new Error("broken")));
  openHouse();
  await pasteImage();

  expect((await screen.findByRole("alert")).textContent).toContain(
    "画像を読み込めませんでした",
  );
  expect(screen.queryByRole("img", { name: "貼った画像" })).toBeNull();
});

/** 中央の点が、この札を指しているようにする。null なら、どの札も指さない。 */
function aimAt(tag: Element | null) {
  document.elementFromPoint = () => tag;
  act(() => {
    for (const draw of drawListeners) draw();
  });
}

/** 指す機器を、マウス（fine）か指（それ以外）にする。打つ欄の部品も matchMedia を使う。 */
function stubPointer(isFine: boolean) {
  vi.stubGlobal("matchMedia", (query: string) => ({
    matches: isFine && query === "(pointer: fine)",
    addListener: () => {},
    removeListener: () => {},
    addEventListener: () => {},
    removeEventListener: () => {},
  }));
}

const preview = () =>
  screen.queryByRole("region", { name: "メモのプレビュー" });
/** 大きくなるまでの時間より長く待つ */
const waitPastPreview = () =>
  new Promise((resolve) => setTimeout(resolve, 500));

test("中央の点を札に合わせると、その場所で大きくなり、外すと札に戻る", async () => {
  stubPointer(true);
  memos = [{ ...MEMO, text: "網戸を確かめる" }];
  openHouse();

  aimAt(await button("棚のメモ"));
  const shown = await screen.findByRole("region", { name: "メモのプレビュー" });
  expect(shown.textContent).toContain("網戸を確かめる");

  aimAt(null);
  await waitFor(() => expect(preview()).toBeNull());
});

test("指で操作する端末では、札が中央にあっても大きくしない", async () => {
  stubPointer(false);
  memos = [MEMO];
  openHouse();

  aimAt(await button("棚のメモ"));
  await waitPastPreview();

  expect(preview()).toBeNull();
});

test("札から開いたメモは、浮いたダイアログに出し、Esc で閉じる", async () => {
  memos = [{ ...MEMO, text: "網戸" }];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  await editor();
  const dialog = screen.getByRole("dialog", { name: "メモのノート" });
  // 右の列のノートと違い、横に広げる操作は無い
  expect(screen.queryByRole("button", { name: "横に広げる" })).toBeNull();

  // 日本語の変換をやめる Esc と、チャットなど、ほかの部品での Esc では閉じない
  fireEvent.keyDown(dialog, { key: "Escape", isComposing: true });
  fireEvent.keyDown(await button("チャットを広げる"), { key: "Escape" });
  screen.getByRole("dialog", { name: "メモのノート" });

  fireEvent.keyDown(dialog, { key: "Escape" });
  expect(screen.queryByRole("dialog", { name: "メモのノート" })).toBeNull();
});

test("押したボタンが押せなくなって選択が外れても、Esc で閉じる", async () => {
  memos = [MEMO];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  await editor();

  fireEvent.keyDown(document.body, { key: "Escape" });

  expect(screen.queryByRole("dialog", { name: "メモのノート" })).toBeNull();
});

test("閉じたメモは、視点を動かすまで大きくし直さない", async () => {
  stubPointer(true);
  memos = [MEMO];
  openHouse();
  fireEvent.click(await button("棚のメモ"));
  fireEvent.click(await button("閉じる"));

  aimAt(await button("棚のメモ"));
  await waitPastPreview();
  expect(preview()).toBeNull();

  viewpoint = { ...VIEWPOINT, yaw: 0.5 };
  aimAt(null);
  aimAt(await button("棚のメモ"));
  await screen.findByRole("region", { name: "メモのプレビュー" });
});

test("大きくなったメモは、家の中の物と同じように、近づくと大きく、離れると小さくなる", async () => {
  stubPointer(true);
  memos = [MEMO];
  openHouse();
  const tag = await button("棚のメモ");
  aimAt(tag);
  const shown = await screen.findByRole("region", { name: "メモのプレビュー" });
  // 札と同じ所に置き、倍率は、札の場所と一緒に決める
  const place = shown.closest<HTMLElement>("[style*='--memo-scale']");
  expect(place?.contains(tag)).toBe(true);
  const scaleFrom = (meters: number) => {
    distance = meters;
    aimAt(tag);
    return Number(place?.style.getPropertyValue("--memo-scale"));
  };

  expect(scaleFrom(2)).toBe(1);
  expect(scaleFrom(1.6)).toBeCloseTo(1.25);
  expect(scaleFrom(2.5)).toBeCloseTo(0.8);
  // 遠くでも読めて、目の前でも画面に収まる大きさで止める
  expect(scaleFrom(5)).toBe(0.7);
  expect(scaleFrom(0.5)).toBe(1.5);
});

test("大きくなったメモを押すと、書き足せる", async () => {
  stubPointer(true);
  memos = [{ ...MEMO, text: "網戸" }];
  openHouse();
  aimAt(await button("棚のメモ"));

  fireEvent.click(await button("クリックで編集"));

  expect((await editor()).state.doc.toString()).toBe("網戸");
  expect(preview()).toBeNull();
});
