// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";
import type { FloorPlanDrawing, PlacedFloorPlan } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { FloorPlansPage } from "../../src/pages/FloorPlansPage";
import { createQueryClient } from "../../src/query-client";

// 3DGS は読まずに、2 階分の空の図を出す
vi.mock("../../src/overhead-map/use-floor-pictures", () => ({
  useFloorPictures: (_fetchSplat: unknown, floorHeights: number[]) => ({
    status: "ready",
    pictures: floorHeights.map((floorHeight) => ({
      floorHeight,
      area: { left: 0, top: 0, width: 200, height: 200 },
      columns: 1,
      rows: 1,
      pixels: new Uint8ClampedArray(4),
    })),
  }),
}));
// 家の断面も、空の図を出す
vi.mock("../../src/overhead-map/use-house-splats", () => ({
  useHouseSplats: () => ({ status: "loading" }),
}));
vi.mock("../../src/floors/use-house-slices", () => ({
  useHouseSlices: () => ({
    status: "ready",
    slices: {
      lowest: -1,
      highest: 6,
      draw: () => ({
        area: { left: 0, top: 0, width: 200, height: 200 },
        columns: 1,
        rows: 1,
        pixels: new Uint8ClampedArray(4),
      }),
    },
  }),
}));
// jsdom は、画像を読まない
vi.mock("../../src/floor-plans/use-plan-image", () => ({
  usePlanImage: (file?: Blob) => file && { url: "blob:plan", height: 0.5 },
}));

const GROUND: PlacedFloorPlan = {
  floor_height_m: 0,
  file_id: 7,
  page_number: 1,
  pins: [
    { on_image: [10, 10], on_floor: [40, 20] },
    { on_image: [110, 60], on_floor: [140, 70] },
  ],
};

let drawing: FloorPlanDrawing;
let sent: PlacedFloorPlan[][];
let imageUrls: string[];

// 初めて読み込むときは時間がかかるので、テストの待ち時間に入れない
beforeAll(async () => {
  await import("../../src/floor-plans/FloorPlanFlow");
});

beforeEach(() => {
  drawing = {
    building_floors: null,
    floor_heights_m: [0, 3],
    candidates: [
      { file_id: 7, original_name: "1 階.png", content_type: "image/png" },
      { file_id: 8, original_name: "2 階.png", content_type: "image/png" },
      { file_id: 6, original_name: "外観.png", content_type: "image/png" },
    ],
    floor_plans: [],
  };
  sent = [];
  imageUrls = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.url.endsWith("/companies/me/properties")) {
        return Response.json([{ id: 1, name: "見本レジデンス 101" }]);
      }
      if (request.url.endsWith("/pages")) {
        return Response.json({ page_count: 3 });
      }
      if (request.url.endsWith("/floors")) {
        return Response.json(
          drawing.floor_heights_m.map((height_m) => ({
            height_m,
            has_floor_plan: false,
            room_count: 0,
          })),
        );
      }
      if (request.url.endsWith("/rooms")) return Response.json({ rooms: [] });
      if (/\/(image|thumbnail)\b/.test(request.url)) {
        imageUrls.push(request.url);
        return new Response(new Blob(["image"], { type: "image/jpeg" }));
      }
      if (request.method === "GET") return Response.json(drawing);
      const plans = await request.json();
      sent.push(plans);
      return Response.json(plans);
    },
  });
  // jsdom に無いもの。一覧の画像は、どれも画面に入ったことにする
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(readonly tell: IntersectionObserverCallback) {}
      observe() {
        const entry = { isIntersecting: true } as IntersectionObserverEntry;
        this.tell([entry], this as unknown as IntersectionObserver);
      }
      disconnect() {}
    },
  );
  URL.createObjectURL = () => "blob:thumbnail";
  URL.revokeObjectURL = () => {};
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  // jsdom に無いもの。画面の 1 px を、図の 1 にする
  Object.assign(SVGElement.prototype, {
    getScreenCTM: () => ({ a: 1, inverse: () => undefined }),
    setPointerCapture: () => {},
  });
  vi.stubGlobal(
    "DOMPoint",
    class {
      constructor(
        readonly x: number,
        readonly y: number,
      ) {}
      matrixTransform() {
        return this;
      }
    },
  );
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function openPage() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company/properties/1/floor-plans"]}>
        <Routes>
          <Route
            path="/company/properties/:propertyId/floor-plans"
            element={<FloorPlansPage />}
          />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await screen.findByRole("heading");
}

function press(name: string) {
  fireEvent.click(screen.getByRole("button", { name }));
}

/** 一覧の画像。選んであれば、名前の後に階が付く。 */
const tile = (name: string) =>
  screen.findByRole<HTMLButtonElement>("button", { name });

/** 階数を決めて、階の高さは直さずに、間取り図を選ぶ手順へ進む。 */
async function decideFloorCount(count?: string) {
  const field = await screen.findByLabelText<HTMLInputElement>("家の階数");
  if (count) fireEvent.change(field, { target: { value: count } });
  press("次へ");
  press("次へ");
}

async function choose(...names: string[]) {
  for (const name of names) fireEvent.click(await tile(name));
}

const currentStep = () =>
  document.querySelector('[aria-current="step"]')?.textContent;

/** 図の上を、角から反対の角へドラッグする。 */
async function drag(
  picture: string,
  [fromX, fromY]: [number, number],
  [toX, toY]: [number, number],
) {
  const map = await screen.findByRole("img", { name: picture });
  fireEvent.pointerDown(map, { clientX: fromX, clientY: fromY, button: 0 });
  fireEvent.pointerMove(map, { clientX: toX, clientY: toY });
  fireEvent.pointerUp(map, { clientX: toX, clientY: toY });
}

test("階数を決め、選んだ順に 1 階から重ねて保存する", async () => {
  drawing.building_floors = 2;
  await openPage();
  await decideFloorCount();
  await choose("1 階.png", "2 階.png");
  press("次へ");
  screen.getByText("1. 間取り図の上で、角から反対の角へドラッグしてください");
  await drag("間取り図", [10, 10], [110, 60]);
  screen.getByText(
    "2. 上から見た家の図で、同じ角から反対の角へドラッグしてください",
  );
  await drag("上から見た 1 階", [40, 20], [140, 70]);

  press("2 階");
  await drag("間取り図", [10, 10], [110, 60]);
  await drag("上から見た 2 階", [40, 20], [140, 70]);

  // 1 回目の返事を待たずに、2 回押す
  press("保存して区画へ進む");
  press("保存して区画へ進む");
  await screen.findByRole("button", { name: "部屋を保存する" });

  expect(sent).toEqual([
    [GROUND, { ...GROUND, floor_height_m: 3, file_id: 8 }],
  ]);
});

test("階数の初めの値は、建物の階数。無ければ、スキャンで測れた階の数", async () => {
  drawing.building_floors = 10;
  await openPage();
  const field = await screen.findByLabelText<HTMLInputElement>("家の階数");
  expect(field.value).toBe("10");
  cleanup();

  drawing.building_floors = null;
  await openPage();
  expect(
    (await screen.findByLabelText<HTMLInputElement>("家の階数")).value,
  ).toBe("2");
});

test("選んだ画像を外すと、後ろの番号を詰める。階数より多くは選べない", async () => {
  await openPage();
  await decideFloorCount("2");
  await choose("外観.png", "1 階.png");
  await tile("外観.png（1 階）");
  await tile("1 階.png（2 階）");
  expect((await tile("2 階.png")).disabled).toBe(true);

  await choose("外観.png（1 階）");
  await tile("1 階.png（1 階）");
  await choose("2 階.png");
  await tile("2 階.png（2 階）");

  // 階数を減らすと、上の階の画像が外れる
  press("戻る");
  press("戻る");
  await decideFloorCount("1");
  await tile("1 階.png（1 階）");
  await tile("2 階.png");
});

test("印が足りない階があれば、送らずに、その階を出して知らせる", async () => {
  drawing.floor_plans = [GROUND];
  await openPage();
  await decideFloorCount();
  await choose("2 階.png");
  press("次へ");
  press("保存して区画へ進む");

  screen.getByText(
    "間取り図と家の図の両方で、角から反対の角へドラッグしてください",
  );
  await screen.findByRole("img", { name: "上から見た 2 階" });
  expect(sent).toEqual([]);
});

test("保存してある物件でも最初の手順から始め、重ねた図を選んだ状態にしておく", async () => {
  drawing.floor_plans = [GROUND];
  await openPage();
  await decideFloorCount();
  await tile("1 階.png（1 階）");
  press("次へ");
  const map = await screen.findByRole("img", { name: "上から見た 1 階" });
  fireEvent.pointerDown(map, { clientX: 45, clientY: 20, button: 0 });
  fireEvent.pointerMove(map, { clientX: 60, clientY: 30 });
  fireEvent.pointerUp(map);
  fireEvent.pointerMove(map, { clientX: 150, clientY: 150 });
  press("保存して区画へ進む");
  await screen.findByRole("button", { name: "部屋を保存する" });
  expect(sent[0][0].pins.map((pin) => pin.on_floor)).toEqual([
    [60, 30],
    [140, 70],
  ]);

  press("戻る");
  press("戻る");
  await choose("1 階.png（1 階）");
  press("次へ");
  screen.getByText("この階の間取り図は、選んでいません");
  press("保存して区画へ進む");
  await screen.findByRole("button", { name: "部屋を保存する" });
  expect(sent[1]).toEqual([]);
});

test("PDF は、ページを 1 枚ずつ並べる", async () => {
  drawing.candidates = [
    { file_id: 9, original_name: "図面.pdf", content_type: "application/pdf" },
  ];
  await openPage();
  await decideFloorCount();
  await tile("図面.pdf 1 ページ");
  await tile("図面.pdf 3 ページ");
  await choose("図面.pdf 2 ページ");
  press("次へ");
  await drag("間取り図", [10, 10], [110, 60]);
  await drag("上から見た 1 階", [40, 20], [140, 70]);
  press("保存して区画へ進む");
  await screen.findByRole("button", { name: "部屋を保存する" });

  expect(sent[0]).toEqual([{ ...GROUND, file_id: 9, page_number: 2 }]);
  for (const end of ["/thumbnail?page=3", "/image?page=2"]) {
    expect(imageUrls.some((url) => url.endsWith(end))).toBe(true);
  }
});

test("押しただけでは印を置かない。選び直しても、同じ階の同じ図なら印が残る", async () => {
  await openPage();
  await decideFloorCount();
  await choose("1 階.png");
  press("次へ");
  await drag("間取り図", [10, 10], [11, 11]);
  screen.getByText("1. 間取り図の上で、角から反対の角へドラッグしてください");
  await drag("間取り図", [10, 10], [110, 60]);

  press("戻る");
  await choose("1 階.png（1 階）", "1 階.png");
  press("次へ");
  screen.getByText(
    "2. 上から見た家の図で、同じ角から反対の角へドラッグしてください",
  );
});

test("スキャンで測れた階より多く選ぶと、重ねられない階があると知らせる", async () => {
  drawing.building_floors = 3;
  await openPage();
  await decideFloorCount();
  await choose("1 階.png", "2 階.png", "外観.png");
  press("次へ");

  await screen.findByText(/床の高さを決めた階は 2 つ/);
  expect(screen.queryByRole("button", { name: "3 階" })).toBeNull();
});

test("資料に画像が無ければ、足せる画面を案内する", async () => {
  drawing.candidates = [];
  await openPage();
  await decideFloorCount();
  expect(currentStep()).toBe("3. 間取り図を選ぶ");

  const link = await screen.findByRole("link", {
    name: "資料に間取り図を足す",
  });
  expect(link.getAttribute("href")).toBe("/company/properties/1/documents");
});
