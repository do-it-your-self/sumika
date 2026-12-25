// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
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
// jsdom は、画像を読まない
vi.mock("../../src/floor-plans/use-plan-image", () => ({
  usePlanImage: (file?: Blob) => file && { url: "blob:plan", height: 0.5 },
}));

const GROUND: PlacedFloorPlan = {
  floor_height_m: 0,
  file_id: 7,
  pins: [
    { on_image: [10, 10], on_floor: [40, 20] },
    { on_image: [110, 60], on_floor: [140, 70] },
  ],
};

let drawing: FloorPlanDrawing;
let sent: PlacedFloorPlan[][];

beforeEach(() => {
  drawing = {
    floor_heights_m: [0, 3],
    candidates: [
      { file_id: 7, original_name: "1 階.png" },
      { file_id: 8, original_name: "2 階.png" },
    ],
    floor_plans: [],
  };
  sent = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.url.endsWith("/companies/me/properties")) {
        return Response.json([{ id: 1, name: "見本レジデンス 101" }]);
      }
      if (request.url.endsWith("/image")) {
        return new Response(new Blob(["image"], { type: "image/jpeg" }));
      }
      if (request.method === "GET") return Response.json(drawing);
      const plans = await request.json();
      sent.push(plans);
      return Response.json(plans);
    },
  });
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
  await screen.findByText("見本レジデンス 101");
}

function press(name: string) {
  fireEvent.click(screen.getByRole("button", { name }));
}

async function chooseImage(name: string) {
  const choice = await screen.findByLabelText("間取り図", {
    selector: "select",
  });
  const { value } = screen.getByRole<HTMLOptionElement>("option", { name });
  fireEvent.change(choice, { target: { value } });
}

/** 図の上を、順に押していく。 */
async function tap(picture: string, ...points: [number, number][]) {
  const map = await screen.findByRole("img", { name: picture });
  for (const [clientX, clientY] of points) {
    fireEvent.pointerDown(map, { clientX, clientY, button: 0 });
    fireEvent.pointerUp(map);
  }
}

test("階ごとに画像を選び、同じ角を 2 か所ずつ押して重ねる", async () => {
  await openPage();
  await chooseImage("1 階.png");
  // 3 か所目を押しても、印は増えない
  await tap("間取り図", [10, 10], [110, 60], [300, 300]);
  await tap("上から見た 1 階", [40, 20], [140, 70]);

  press("2 階");
  await chooseImage("2 階.png");
  await tap("間取り図", [10, 10], [110, 60]);
  await tap("上から見た 2 階", [40, 20], [140, 70]);

  // 1 回目の返事を待たずに、2 回押す
  press("間取り図を保存する");
  press("間取り図を保存する");
  await screen.findByText("保存しました");

  expect(sent).toEqual([
    [GROUND, { ...GROUND, floor_height_m: 3, file_id: 8 }],
  ]);
});

test("印が足りない階があれば、送らずに、その階を出して知らせる", async () => {
  drawing.floor_plans = [GROUND];
  await openPage();
  await screen.findByRole("img", { name: "上から見た 1 階" });
  press("2 階");
  await chooseImage("2 階.png");
  await tap("間取り図", [10, 10]);
  press("1 階");
  press("間取り図を保存する");

  screen.getByText("印が足りません。同じ角を 2 か所ずつ押してください");
  await screen.findByRole("img", { name: "上から見た 2 階" });
  expect(sent).toEqual([]);
});

test("重ねてある間取り図の印を動かし、使わないことにもできる", async () => {
  drawing.floor_plans = [GROUND];
  await openPage();
  const map = await screen.findByRole("img", { name: "上から見た 1 階" });
  fireEvent.pointerDown(map, { clientX: 45, clientY: 20, button: 0 });
  fireEvent.pointerMove(map, { clientX: 60, clientY: 30 });
  fireEvent.pointerUp(map);
  fireEvent.pointerMove(map, { clientX: 150, clientY: 150 });
  press("間取り図を保存する");
  await screen.findByText("保存しました");
  expect(sent[0][0].pins.map((pin) => pin.on_floor)).toEqual([
    [60, 30],
    [140, 70],
  ]);

  await chooseImage("使わない");
  press("間取り図を保存する");
  await screen.findByText("保存しました");
  expect(sent[1]).toEqual([]);
});

test("資料に画像が無ければ、足せる画面を案内する", async () => {
  drawing.candidates = [];
  await openPage();

  const link = await screen.findByRole("link", {
    name: "資料に間取り図の画像を足す",
  });
  expect(link.getAttribute("href")).toBe("/company/properties/1/documents");
});
