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
import { afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";
import type { RoomDrawing, RoomShape } from "../../src/api";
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

const LIVING: RoomShape = {
  name: "リビング",
  floor_height_m: 0,
  outline: [
    [0, 0],
    [60, 0],
    [60, 60],
    [0, 60],
  ],
};

let drawing: RoomDrawing;
let floorHeights: number[];
let sent: RoomShape[][];

// 初めて読み込むときは時間がかかるので、テストの待ち時間に入れない
beforeAll(async () => {
  await import("../../src/floor-plans/FloorPlanFlow");
});

beforeEach(() => {
  drawing = { rooms: [] };
  floorHeights = [0, 3];
  sent = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.url.endsWith("/companies/me/properties")) {
        return Response.json([{ id: 1, name: "見本レジデンス 101" }]);
      }
      if (request.method === "GET" && request.url.endsWith("/floor-plans")) {
        return Response.json({
          building_floors: null,
          floor_heights_m: floorHeights,
          candidates: [],
          floor_plans: [],
        });
      }
      if (request.url.endsWith("/floors")) {
        return Response.json(
          floorHeights.map((height_m) => ({
            height_m,
            has_floor_plan: false,
            room_count: 0,
          })),
        );
      }
      if (request.method === "GET") return Response.json(drawing);
      const rooms = await request.json();
      if (request.url.endsWith("/floor-plans")) return Response.json(rooms);
      sent.push(rooms);
      return Response.json(rooms);
    },
  });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  // jsdom に無いもの。画面の 1 px を、家の 1 m にする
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
  await screen.findByLabelText("家の階数");
  press("次へ");
  press("次へ");
  press("次へ");
  press("保存して区画へ進む");
  await screen.findByRole("button", { name: "部屋を保存する" });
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

const nameInput = () => screen.getByLabelText("部屋の名前");

function writeName(value: string) {
  fireEvent.change(nameInput(), { target: { value } });
}

test("部屋を囲んで名前を付け、保存する。隣の部屋とは、角がそろう", async () => {
  await openPage();
  await screen.findByRole("img", { name: "上から見た 1 階" });
  tap([0, 0], [60, 0], [60, 60], [0, 60], [3, 3]);
  expect(document.activeElement).toBe(nameInput());
  writeName("リビング");

  tap([65, 5], [120, 0], [120, 60], [55, 65], [65, 5]);
  writeName("台所");

  press("2 階");
  tap([0, 0], [60, 0], [30, 60], [0, 0]);
  writeName("寝室");

  // 1 回目の返事を待たずに、2 回押す
  press("部屋を保存する");
  press("部屋を保存する");
  await screen.findByText("保存しました");

  expect(sent).toEqual([
    [
      LIVING,
      {
        name: "台所",
        floor_height_m: 0,
        outline: [
          [60, 0],
          [120, 0],
          [120, 60],
          [60, 60],
        ],
      },
      {
        name: "寝室",
        floor_height_m: 3,
        outline: [
          [0, 0],
          [60, 0],
          [30, 60],
        ],
      },
    ],
  ]);
});

test("名前の無い部屋か、囲んでいる途中の部屋があれば、送らずに知らせる", async () => {
  await openPage();
  await screen.findByRole("img");
  tap([0, 0], [60, 0], [60, 60], [0, 0]);
  press("2 階");
  tap([0, 0]);
  press("部屋を保存する");
  screen.getByText("囲んでいる途中の部屋を、囲み終えてください");

  press("1 つ戻す");
  press("部屋を保存する");
  screen.getByText("部屋の名前を書いてください");
  screen.getByRole("img", { name: "上から見た 1 階" });
  expect(nameInput()).toBeTruthy();
  expect(sent).toEqual([]);
});

test("保存してある部屋を選んで、角を動かし、消す", async () => {
  drawing.rooms = [LIVING];
  await openPage();
  const map = await screen.findByRole("img");
  fireEvent.pointerDown(map, { clientX: 61, clientY: 61, button: 0 });
  fireEvent.pointerMove(map, { clientX: 90, clientY: 90 });
  fireEvent.pointerUp(map);
  fireEvent.pointerMove(map, { clientX: 150, clientY: 150 });
  press("部屋を保存する");
  await waitFor(() => expect(sent[0][0].outline[2]).toEqual([90, 90]));

  tap([190, 190]);
  expect(screen.queryByLabelText("部屋の名前")).toBeNull();
  tap([30, 30]);
  press("消す");
  await waitFor(() => {
    press("部屋を保存する");
    expect(sent[1]).toEqual([]);
  });
});
