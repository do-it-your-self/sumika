// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { WalkArea, WalkAreaDrawing } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { WalkAreaPage } from "../../src/pages/WalkAreaPage";
import { createQueryClient } from "../../src/query-client";

// 3DGS は読まずに、2 階分の空の図を出す
vi.mock("../../src/overhead-map/use-floor-pictures", () => ({
  useFloorPictures: (_fetchSplat: unknown, floorHeights: number[]) => ({
    status: "ready",
    pictures: floorHeights.map((floorHeight) => ({
      floorHeight,
      area: { left: 0, top: 0, width: 100, height: 100 },
      columns: 1,
      rows: 1,
      pixels: new Uint8ClampedArray(4),
    })),
  }),
}));

let drawing: WalkAreaDrawing;
let sent: WalkArea[];

async function answer(request: Request) {
  if (request.method === "GET") return Response.json(drawing);
  const area = await request.json();
  sent.push(area);
  return Response.json(area);
}

beforeEach(() => {
  drawing = {
    property_name: "見本レジデンス 101",
    floor_heights_m: [0, 3],
    walk_area: null,
  };
  sent = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: answer as typeof fetch,
  });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  // jsdom に無いもの。画面の 1 px を、家の 1 m にする
  Object.assign(SVGElement.prototype, {
    getScreenCTM: () => ({ a: 1, inverse: () => undefined }),
    setPointerCapture: () => {},
    hasPointerCapture: () => true,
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
      <MemoryRouter initialEntries={["/company/properties/1/walk-area"]}>
        <Routes>
          <Route
            path="/company/properties/:propertyId/walk-area"
            element={<WalkAreaPage />}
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

/** 図の上を、順に押していく。 */
function tap(...points: [number, number][]) {
  for (const [clientX, clientY] of points) {
    const map = screen.getByRole("img");
    fireEvent.pointerDown(map, { clientX, clientY, button: 0 });
    fireEvent.pointerUp(map, { clientX, clientY });
  }
}

test("範囲と階段と立つ位置を描いて保存する", async () => {
  await openPage();
  await screen.findByRole("img", { name: "上から見た 1 階" });
  tap([0, 0], [40, 0], [40, 40], [0, 40], [2, 2]);

  press("階段をなぞる");
  tap([38, 20], [60, 20]);
  // 折り返した先は、2 階の図でなぞる
  press("2 階");
  tap([60, 60], [38, 60]);
  press("なぞり終える");
  press("範囲を囲む");
  tap([0, 50], [40, 50], [40, 90], [0, 90], [0, 50]);

  press("1 階");
  press("立つ位置を置く");
  const map = screen.getByRole("img");
  fireEvent.pointerDown(map, { clientX: 10, clientY: 10, button: 0 });
  fireEvent.pointerMove(map, { clientX: 30, clientY: 10 });
  fireEvent.pointerUp(map);

  // 1 回目の返事を待たずに、2 回押す
  press("歩ける範囲を保存する");
  press("歩ける範囲を保存する");
  await screen.findByText("保存しました");

  expect(sent).toEqual([
    {
      floors: [
        {
          floor_height_m: 0,
          outline: [
            [0, 0],
            [40, 0],
            [40, 40],
            [0, 40],
          ],
        },
        {
          floor_height_m: 3,
          outline: [
            [0, 50],
            [40, 50],
            [40, 90],
            [0, 90],
          ],
        },
      ],
      stairs: [
        {
          lower_floor_height_m: 0,
          upper_floor_height_m: 3,
          path: [
            [38, 20],
            [60, 20],
            [60, 60],
            [38, 60],
          ],
          width_m: 0.5,
        },
      ],
      start: { floor_height_m: 0, x: 10, z: 10, yaw: -Math.PI / 2 },
    },
  ]);
});

test("足りないものがあれば、送らずに知らせる", async () => {
  await openPage();
  await screen.findByRole("img");
  press("歩ける範囲を保存する");
  screen.getByText("歩ける範囲を囲んでください");

  tap([0, 0], [40, 0]);
  press("歩ける範囲を保存する");
  screen.getByText("描いている途中のものを、描き終えてください");
  expect(sent).toEqual([]);
});

test("保存してある範囲を選んで、角を動かし、消す", async () => {
  drawing.walk_area = {
    floors: [
      {
        floor_height_m: 0,
        outline: [
          [0, 0],
          [40, 0],
          [40, 40],
          [0, 40],
        ],
      },
    ],
    stairs: [],
    start: { floor_height_m: 0, x: 10, z: 10, yaw: 0 },
  };
  await openPage();
  const map = await screen.findByRole("img");
  fireEvent.pointerDown(map, { clientX: 41, clientY: 41, button: 0 });
  fireEvent.pointerMove(map, { clientX: 70, clientY: 70 });
  fireEvent.pointerUp(map);
  press("歩ける範囲を保存する");
  await waitFor(() => expect(sent[0].floors[0].outline[2]).toEqual([70, 70]));

  press("消す");
  await waitFor(() => press("歩ける範囲を保存する"));
  screen.getByText("歩ける範囲を囲んでください");
});

test("床の高さが無い家では、描けないことを知らせる", async () => {
  drawing.floor_heights_m = [];
  await openPage();

  await screen.findByText(
    "この家は、床の高さがまだ測られていないので、範囲を描けません",
  );
  expect(screen.queryByRole("button")).toBeNull();
});
