// @vitest-environment jsdom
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
import type { ImageEditRequest, NewMemo } from "../../src/api";
import { client } from "../../src/api/client.gen";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import { ImageEditLayer } from "../../src/image-editing/ImageEditLayer";
import { createQueryClient } from "../../src/query-client";

const VIEWPOINT = { x: 1, y: 1.5, z: 2, yaw: 0, pitch: 0 };

let surface: [number, number, number] | null;
let edits: ImageEditRequest[];
let memos: NewMemo[];
let isMemoBroken: boolean;
/** 画像を作る返事。順に使い、最後の 1 つは使い回す */
let answers: (() => Response)[];
/** 作る返事を、呼ぶまで届けない */
let holdEdit: boolean;
let finishEdit: () => void;
const onUnsavedChange = vi.fn<(hasUnsaved: boolean) => void>();

const sendEvent = (event: object) => () =>
  new Response(`: ping\n\ndata: ${JSON.stringify(event)}\n\n`, {
    headers: { "Content-Type": "text/event-stream" },
  });
const created = (picture: string) =>
  sendEvent({ type: "edited_image", picture });
const failed = (reason: string) =>
  sendEvent({ type: "image_edit_failure", reason });

beforeEach(() => {
  surface = [1, 1, 0];
  edits = [];
  memos = [];
  isMemoBroken = false;
  answers = [created("NEW1"), created("NEW2")];
  holdEdit = false;
  onUnsavedChange.mockClear();
  // jsdom は、大きさも、指を追うことも、canvas も持たない
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, 0, 200, 100),
  );
  Element.prototype.setPointerCapture = () => {};
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  vi.spyOn(HTMLCanvasElement.prototype, "toDataURL").mockImplementation(
    (type) => {
      if (type === "image/png") return "data:image/png;base64,LINES";
      return "data:image/jpeg;base64,SCREEN";
    },
  );
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.method === "GET") return Response.json([]);
      const body = await request.json();
      if (new URL(request.url).pathname.endsWith("/memos")) {
        memos.push(body);
        if (isMemoBroken) return Response.json({}, { status: 500 });
        return Response.json({ id: memos.length }, { status: 201 });
      }
      edits.push(body);
      const [answer] = answers;
      if (answers.length > 1) answers.shift();
      if (holdEdit) {
        await new Promise<void>((resolve) => {
          finishEdit = resolve;
        });
      }
      return answer();
    },
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function House() {
  const [place, setPlace] = useState<HTMLElement | null>(null);
  const [isActive, setIsActive] = useState(true);
  const [scene] = useState(() => {
    const canvas = document.createElement("canvas");
    Object.defineProperties(canvas, {
      clientWidth: { value: 1920 },
      clientHeight: { value: 1080 },
    });
    return {
      canvas,
      viewpoint: VIEWPOINT,
      onDraw: (listener: () => void) => {
        listener();
        return () => {};
      },
      findSurface: () => {
        if (!surface) return null;
        return { point: surface, splats: [[7, 0.6]] };
      },
      capture: () => document.createElement("canvas"),
    } as unknown as SplatScene;
  });
  return (
    <>
      {isActive && (
        <ImageEditLayer
          propertyId={7}
          scene={scene}
          onUnsavedChange={onUnsavedChange}
          panel={{ place, isCollapsed: false, onExpand: () => {} }}
        />
      )}
      <button type="button" onClick={() => setIsActive(false)}>
        歩く
      </button>
      <div ref={setPlace} />
    </>
  );
}

const openHouse = () =>
  render(
    <QueryClientProvider client={createQueryClient()}>
      <House />
    </QueryClientProvider>,
  );
const findButton = (name: string) =>
  screen.findByRole<HTMLButtonElement>("button", { name });
const press = async (name: string) => fireEvent.click(await findButton(name));
const instruct = async (text: string) =>
  fireEvent.change(
    await screen.findByRole("textbox", { name: "どう変えるか" }),
    {
      target: { value: text },
    },
  );
const overlay = () =>
  screen
    .queryByRole("img", { name: "AI が作ったイメージ" })
    ?.getAttribute("src");

function circle() {
  const area = screen.getByRole("img", { name: "変える所を囲む所" });
  fireEvent.pointerDown(area, { pointerId: 1, clientX: 100, clientY: 50 });
  fireEvent.pointerMove(area, { pointerId: 1, clientX: 150, clientY: 75 });
  fireEvent.lostPointerCapture(area, { pointerId: 1 });
}
const CIRCLE = [
  [0, 0],
  [0.5, 0.25],
];

async function createPicture(text: string) {
  await instruct(text);
  circle();
  await press("画像を作る");
  await findButton("この画像に続けて指示する");
}

test("囲むまでは作れず、囲みを消すと、また作れなくなる", async () => {
  openHouse();
  await instruct("壁を白く");
  expect((await findButton("画像を作る")).disabled).toBe(true);
  circle();
  expect((await findButton("画像を作る")).disabled).toBe(false);
  await press("囲みを消す");
  expect((await findButton("画像を作る")).disabled).toBe(true);
});

test("囲むまでは案内を出し、囲みを消すと、また出す", async () => {
  openHouse();
  const guide = () => screen.queryByText("変えたい場所をペンで囲んでください");
  await instruct("壁を白く");
  expect(guide()).not.toBeNull();
  circle();
  expect(guide()).toBeNull();
  await press("囲みを消す");
  expect(guide()).not.toBeNull();
});

test.each(["この画像に続けて指示する", "元の画像からやり直す"])(
  "「%s」のあとも、囲み直すまで作れない",
  async (next) => {
    openHouse();
    await createPicture("壁を白く");
    await press(next);
    await instruct("壁を青く");
    expect((await findButton("画像を作る")).disabled).toBe(true);
    circle();
    expect((await findButton("画像を作る")).disabled).toBe(false);
  },
);

test("指示が空のときは作れず、500 文字までしか打てない", async () => {
  openHouse();
  circle();
  expect((await findButton("画像を作る")).disabled).toBe(true);
  await instruct("  ");
  expect((await findButton("画像を作る")).disabled).toBe(true);
  await instruct("壁を白く");
  expect((await findButton("画像を作る")).disabled).toBe(false);
  expect(screen.getByRole<HTMLTextAreaElement>("textbox").maxLength).toBe(500);
});

test("続けて 2 回押しても 1 回だけ送り、作成中はボタンを押せない", async () => {
  holdEdit = true;
  openHouse();
  await instruct("壁を白く");
  circle();
  const button = await findButton("画像を作る");
  // 1 回目の処理が画面に出る前に、2 回目を押す
  act(() => {
    button.click();
    button.click();
  });

  await screen.findByText(/画像を作っています/);
  expect(button.disabled).toBe(true);
  await waitFor(() => expect(edits).toHaveLength(1));
  await act(async () => finishEdit());
  await findButton("この画像に続けて指示する");
  expect(edits).toEqual([
    { picture: "SCREEN", markup: "LINES", instruction: "壁を白く" },
  ]);
  await screen.findByText("メモに残しました");
  expect(memos).toHaveLength(1);
});

test("囲んだ線だけの画像も送る。囲みは消せる", async () => {
  openHouse();
  await instruct("ソファを置いて");
  circle();
  circle();
  await press("囲みを消す");
  expect(screen.queryByRole("button", { name: "囲みを消す" })).toBeNull();
  circle();
  await press("画像を作る");

  await findButton("この画像に続けて指示する");
  expect(edits[0].markup).toBe("LINES");
  await waitFor(() => expect(memos).toHaveLength(1));
  expect(memos[0].strokes).toEqual([CIRCLE]);
});

test("パネルをたたんで囲め、広げると打った指示が残っている", async () => {
  openHouse();
  await instruct("ソファを置いて");
  await press("壁紙・家具をたたむ");
  expect(screen.queryByRole("button", { name: "画像を作る" })).toBeNull();
  circle();
  await press("壁紙・家具を広げる");
  await press("画像を作る");

  await findButton("この画像に続けて指示する");
  expect(edits[0]).toEqual({
    picture: "SCREEN",
    markup: "LINES",
    instruction: "ソファを置いて",
  });
});

test("作った画像を家の上に重ね、メモに残し、元の画像に切り替えられる", async () => {
  openHouse();
  await createPicture("壁を白く");

  expect(overlay()).toBe("data:image/jpeg;base64,NEW1");
  await screen.findByText("メモに残しました");
  expect(memos).toEqual([
    {
      strokes: [CIRCLE],
      text: "壁を白く",
      note_strokes: [],
      images: [],
      anchor: [1, 1, 0],
      splats: [[7, 0.6]],
      object_id: null,
      viewpoint: VIEWPOINT,
      thumbnail: "SCREEN",
      original_picture: "SCREEN",
      edited_picture: "NEW1",
    },
  ]);

  await press("元の画像");
  expect(overlay()).toBeUndefined();
  await press("作った画像");
  expect(overlay()).toBe("data:image/jpeg;base64,NEW1");
});

test("続けて指示すると作った画像を変え、メモの元の画像は最初の画面のままにする", async () => {
  openHouse();
  await createPicture("壁を白く");
  await press("この画像に続けて指示する");
  await createPicture("ソファを置いて");

  expect(edits[1]).toEqual({
    picture: "NEW1",
    markup: "LINES",
    instruction: "ソファを置いて",
  });
  await waitFor(() => expect(memos).toHaveLength(2));
  expect(memos[1].original_picture).toBe("SCREEN");
  expect(memos[1].edited_picture).toBe("NEW2");
});

test("Before の見出しの下に、変える前の画像を出し、続けて指示するときは、作った画像を出す", async () => {
  openHouse();
  const before = async () => {
    const picture = await screen.findByRole("img", { name: "変える前の画像" });
    expect(picture.closest("figure")?.textContent).toBe("Before");
    return picture.getAttribute("src");
  };
  expect(await before()).toBe("data:image/jpeg;base64,SCREEN");

  await createPicture("壁を白く");
  await press("この画像に続けて指示する");

  expect(await before()).toBe("data:image/jpeg;base64,NEW1");
});

test("元の画像からやり直すと、家の画面を変える", async () => {
  openHouse();
  await createPicture("壁を白く");
  await press("元の画像からやり直す");
  expect(overlay()).toBeUndefined();
  await createPicture("壁を青く");

  expect(edits[1]).toEqual({
    picture: "SCREEN",
    markup: "LINES",
    instruction: "壁を青く",
  });
});

test("作成中に歩く状態に戻ると、メモにも残さない", async () => {
  holdEdit = true;
  openHouse();
  await instruct("壁を白く");
  circle();
  await press("画像を作る");
  await waitFor(() => expect(edits).toHaveLength(1));
  await press("歩く");
  await act(async () => finishEdit());
  await new Promise((resolve) => setTimeout(resolve, 50));

  expect(memos).toEqual([]);
  expect(overlay()).toBeUndefined();
});

test.each([
  ["busy", "混み合っていて"],
  ["timeout", "時間内に作り終わりませんでした"],
  ["refused", "この指示は受け付けられませんでした"],
  ["unavailable", "今は使えません"],
])("作れなかった理由（%s）を出し、指示と囲みを残す", async (reason, shown) => {
  answers = [failed(reason), created("NEW1")];
  openHouse();
  await instruct("壁を白く");
  circle();
  await press("画像を作る");

  expect((await screen.findByRole("alert")).textContent).toContain(shown);
  expect(memos).toEqual([]);
  await press("画像を作る");
  await findButton("この画像に続けて指示する");
  expect(edits[1]).toEqual(edits[0]);
});

test("API キーが無いときは、API が返した理由を出す", async () => {
  const detail = "画像を作る AI の API キーが設定されていません";
  answers = [() => Response.json({ detail }, { status: 503 })];
  vi.spyOn(console, "error").mockImplementation(() => {});
  openHouse();
  await instruct("壁を白く");
  circle();
  await press("画像を作る");

  expect((await screen.findByRole("alert")).textContent).toBe(detail);
});

test("メモに残せなければ知らせ、もう一度残せる", async () => {
  isMemoBroken = true;
  openHouse();
  await createPicture("壁を白く");
  const again = await findButton("もう一度残す");
  expect(onUnsavedChange).toHaveBeenLastCalledWith(true);

  isMemoBroken = false;
  act(() => {
    again.click();
    again.click();
  });
  await screen.findByText("メモに残しました");
  expect(memos).toHaveLength(2);
  expect(memos[1]).toEqual(memos[0]);
  expect(onUnsavedChange).toHaveBeenLastCalledWith(false);
});

test("札を立てる所が無ければ、理由を出してメモに残さない", async () => {
  surface = null;
  openHouse();
  await createPicture("壁を白く");

  expect((await screen.findByRole("alert")).textContent).toContain(
    "家が写っていない所なので",
  );
  expect(memos).toEqual([]);
  expect(onUnsavedChange).toHaveBeenLastCalledWith(true);
});
