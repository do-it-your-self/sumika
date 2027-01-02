// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeAll, beforeEach, expect, test, vi } from "vitest";
import type { EditedFloor, Floor, RoomShape } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { FloorPlansPage } from "../../src/pages/FloorPlansPage";
import { createQueryClient } from "../../src/query-client";

// 3DGS は読まずに、空の図と断面を出す
vi.mock("../../src/overhead-map/use-house-splats", () => ({
  useHouseSplats: () => ({ status: "loading" }),
}));
vi.mock("../../src/overhead-map/use-floor-pictures", () => ({
  useFloorPictures: () => ({ status: "ready", pictures: [] }),
}));
vi.mock("../../src/floors/use-house-slices", () => ({
  useHouseSlices: () => ({
    status: "ready",
    slices: {
      lowest: -1,
      highest: 8,
      draw: () => ({
        area: { left: 0, top: 0, width: 200, height: 200 },
        columns: 1,
        rows: 1,
        pixels: new Uint8ClampedArray(4),
      }),
    },
  }),
}));

const BEDROOM: RoomShape = {
  name: "寝室",
  floor_height_m: 3,
  outline: [
    [0, 0],
    [60, 0],
    [60, 60],
  ],
};

let floors: Floor[];
let rooms: RoomShape[];
let sentFloors: EditedFloor[][];
let sentRooms: RoomShape[][];
let refusal: Response | null;

beforeAll(async () => {
  await import("../../src/floor-plans/FloorPlanFlow");
});

beforeEach(() => {
  floors = [
    { height_m: 0, has_floor_plan: false, room_count: 0 },
    { height_m: 3, has_floor_plan: true, room_count: 1 },
  ];
  rooms = [BEDROOM];
  sentFloors = [];
  sentRooms = [];
  refusal = null;
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      const { method, url } = request;
      if (url.endsWith("/floors")) {
        if (method === "GET") return Response.json(floors);
        const edited: EditedFloor[] = await request.json();
        sentFloors.push(edited);
        if (refusal) return refusal;
        floors = edited.map(({ height_m }) => ({
          height_m,
          has_floor_plan: false,
          room_count: 0,
        }));
        return Response.json(floors);
      }
      if (url.endsWith("/rooms")) {
        if (method === "GET") return Response.json({ rooms });
        const drawn = await request.json();
        sentRooms.push(drawn);
        return Response.json(drawn);
      }
      if (method === "PUT") return Response.json(await request.json());
      return Response.json({
        building_floors: 2,
        floor_heights_m: floors.map(({ height_m }) => height_m),
        candidates: [],
        floor_plans: [],
      });
    },
  });
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

/** 階の高さを確かめる手順まで進む。 */
async function openFloors() {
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
  screen.getByRole("img", { name: "選んだ高さで切った家の断面" });
}

function press(name: string) {
  fireEvent.click(screen.getByRole("button", { name }));
}

function slideTo(height: number) {
  fireEvent.change(screen.getByLabelText("断面の高さ"), {
    target: { value: String(height) },
  });
}

const floorNames = () =>
  within(screen.getByRole("list", { name: "階" }))
    .getAllByRole("listitem")
    .map((item) => item.querySelector("span")?.textContent);

const currentStep = () =>
  document.querySelector('[aria-current="step"]')?.textContent;

test("階の高さを直すと、描いてある部屋も新しい高さに付いてくる", async () => {
  await openFloors();
  slideTo(3.6);
  press("2 階を今の高さにする");
  // 1 回目の返事を待たずに、2 回押す
  press("次へ");
  press("次へ");
  await waitFor(() => expect(currentStep()).toBe("3. 間取り図を選ぶ"));
  expect(sentFloors).toEqual([
    [
      { height_m: 0, previous_height_m: 0 },
      { height_m: 3.6, previous_height_m: 3 },
    ],
  ]);

  press("次へ");
  press("保存して区画へ進む");
  await screen.findByRole("button", { name: "部屋を保存する" });
  press("部屋を保存する");
  await waitFor(() =>
    expect(sentRooms).toEqual([[{ ...BEDROOM, floor_height_m: 3.6 }]]),
  );
});

test("階を足して消す。消す階に保存したものがあれば、消えることを知らせる", async () => {
  await openFloors();
  slideTo(6);
  press("今の高さに階を足す");
  expect(floorNames()).toEqual(["1 階", "2 階", "3 階"]);
  screen.getByText("家の階数は 2 ですが、床は 3 つあります");

  press("2 階を消す");
  screen.getByText("次へ進むと、元の 2 階の間取り図と、1 つの部屋も消えます");

  press("次へ");
  await waitFor(() =>
    expect(sentFloors).toEqual([
      [
        { height_m: 0, previous_height_m: 0 },
        { height_m: 6, previous_height_m: null },
      ],
    ]),
  );
});

test("消した階とほとんど同じ高さに足すと、元の階に戻る", async () => {
  await openFloors();
  press("2 階を消す");
  slideTo(3.2);
  press("今の高さに階を足す");

  expect(screen.queryByText(/消えます/)).toBeNull();
  press("次へ");
  await waitFor(() =>
    expect(sentFloors[0][1]).toEqual({ height_m: 3.2, previous_height_m: 3 }),
  );
});

test("ほかの階に近すぎる高さには、床を置けない", async () => {
  await openFloors();
  slideTo(0.3);
  press("今の高さに階を足す");
  screen.getByText("1 階の床に近すぎます。もっと離してください");
  press("2 階を今の高さにする");

  expect(floorNames()).toEqual(["1 階", "2 階"]);
  press("2 階の床の高さへ動かす");
  expect(
    screen.getByLabelText("断面の高さ").getAttribute("aria-valuetext"),
  ).toBe("2 階の床から 0.00 メートル上");
});

test("直していなければ、保存せずに進む", async () => {
  await openFloors();
  press("次へ");

  expect(currentStep()).toBe("3. 間取り図を選ぶ");
  expect(sentFloors).toEqual([]);
});

test("階が 1 つも判定されていない家でも、足せば進める", async () => {
  floors = [];
  rooms = [];
  await openFloors();
  press("次へ");
  screen.getByText("階を 1 つ以上足してください");

  slideTo(0);
  press("今の高さに階を足す");
  press("次へ");
  await waitFor(() => expect(currentStep()).toBe("3. 間取り図を選ぶ"));
});

test("保存できなければ、理由を出し、直したものを残す", async () => {
  refusal = Response.json(
    { detail: "ほかの画面で階が直されています。画面を読み込み直してください" },
    { status: 409 },
  );
  await openFloors();
  press("1 階を消す");
  press("次へ");

  await screen.findByText(/ほかの画面で階が直されています/);
  expect(currentStep()).toBe("2. 階の高さを確かめる");
  expect(floorNames()).toEqual(["1 階"]);
});
