// @vitest-environment jsdom
import { PackedSplats } from "@sparkjsdev/spark";
import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Color, Quaternion, Vector3 } from "three";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type {
  FloorPlanInHouse,
  HouseMap as HouseMapDetail,
  RoomInHouse,
} from "../../src/api";
import { client } from "../../src/api/client.gen";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import type { Viewpoint } from "../../src/house-viewer/viewpoint";
import { createQueryClient } from "../../src/query-client";
import { HouseMap } from "../../src/rooms/HouseMap";

// jsdom は、画像を読まない
vi.mock("../../src/floor-plans/use-plan-image", () => ({
  usePlanImage: (file?: Blob) => file && { url: "blob:plan", height: 0.5 },
}));

const INTO_KITCHEN = { x: 5, y: -0.5, z: 1, yaw: 0, pitch: 0 };
const INTO_BEDROOM = { x: 1, y: 2.5, z: 1, yaw: 0, pitch: 0 };

const LIVING = drawRoom(1, "リビング", -2, 0, null);
const KITCHEN = drawRoom(2, "台所", -2, 4, INTO_KITCHEN);
const BEDROOM = drawRoom(3, "寝室", 1, 0, INTO_BEDROOM);
const MAP: HouseMapDetail = {
  floor_heights_m: [-2, 1],
  floor_plans: [drawPlan(9, -2), drawPlan(10, 1)],
  rooms: [LIVING, KITCHEN, BEDROOM],
};

function drawPlan(id: number, floor_height_m: number): FloorPlanInHouse {
  return {
    id,
    floor_height_m,
    pins: [
      { on_image: [0, 0], on_floor: [0, 0] },
      { on_image: [1, 0.5], on_floor: [8, 4] },
    ],
  };
}

function drawRoom(
  id: number,
  name: string,
  floor_height_m: number,
  left: number,
  viewpoint: Viewpoint | null,
): RoomInHouse {
  const right = left + 4;
  return {
    id,
    name,
    floor_height_m,
    outline: [
      [left, 0],
      [right, 0],
      [right, 3],
      [left, 3],
    ],
    viewpoint,
  };
}

let isWide: boolean;
let answer: (url: string) => Response;
let entered: Viewpoint[];
let viewpoint: Viewpoint;
let redraw: () => void;

beforeEach(() => {
  isWide = true;
  answer = (url) => {
    if (url.endsWith("/image")) return new Response(new Blob(["image"]));
    return Response.json(MAP);
  };
  entered = [];
  viewpoint = { x: 1, y: -0.5, z: 1, yaw: 0, pitch: 0 };
  // jsdom は、画面の幅の条件を持たない
  window.matchMedia = () => ({ matches: isWide }) as MediaQueryList;
  // jsdom は、canvas に描けない
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => answer((input as Request).url),
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

/** 1 階に粒が 1 つだけある家。 */
function oneSplat() {
  const splats = new PackedSplats({ maxSplats: 1 });
  splats.pushSplat(
    new Vector3(1, -1, 1),
    new Vector3(0.01, 0.01, 0.01),
    new Quaternion(),
    1,
    new Color("white"),
  );
  return splats;
}

function openMap() {
  const listeners = new Set<() => void>();
  const scene = {
    splats: oneSplat(),
    get viewpoint() {
      return viewpoint;
    },
    onDraw: (listener: () => void) => {
      listeners.add(listener);
      listener();
      return () => listeners.delete(listener);
    },
  } as unknown as SplatScene;
  redraw = () => {
    for (const listener of listeners) listener();
  };
  const queryClient = createQueryClient();
  queryClient.setDefaultOptions({ queries: { retryDelay: 0 } });
  return render(
    <QueryClientProvider client={queryClient}>
      <HouseMap
        propertyId={7}
        scene={scene}
        onEnterRoom={(chosen) => entered.push(chosen)}
      />
    </QueryClientProvider>,
  );
}

function walkTo(x: number, y: number) {
  viewpoint = { ...viewpoint, x, y };
  act(redraw);
}

const enterButton = (name: string) =>
  screen.getByRole<HTMLButtonElement>("button", { name: `${name}へ移る` });
const currentRoom = () => document.querySelector("[aria-live]")?.textContent;

test("歩くと、今いる部屋の名前と、地図の階が変わる", async () => {
  openMap();
  await screen.findByRole("region", { name: "家の地図" });
  expect(currentRoom()).toBe("リビング");
  expect(enterButton("リビング").getAttribute("aria-current")).toBe("location");

  walkTo(6, -0.5);
  expect(currentRoom()).toBe("台所");

  walkTo(1, 2.5);
  expect(currentRoom()).toBe("寝室");
  expect(screen.queryByRole("button", { name: "台所へ移る" })).toBeNull();

  // 2 階の、部屋を描いていない所
  walkTo(6, 2.5);
  expect(currentRoom()).toBe("");
});

test("部屋を押すと移る。見せる所の無い部屋は押せない", async () => {
  openMap();
  await screen.findByRole("region", { name: "家の地図" });
  expect(enterButton("リビング").disabled).toBe(true);

  await userEvent.click(enterButton("台所"));
  expect(entered).toEqual([INTO_KITCHEN]);
});

test("別の階の部屋へも移れる。移ったら、今いる階に戻る", async () => {
  openMap();
  await userEvent.click(await screen.findByRole("button", { name: "2 階" }));
  await userEvent.click(enterButton("寝室"));
  expect(entered).toEqual([INTO_BEDROOM]);

  walkTo(1, 2.5);
  walkTo(1, -0.5);
  expect(enterButton("リビング")).toBeTruthy();
});

test("狭い画面では、地図を閉じて始める", async () => {
  isWide = false;
  openMap();
  const toggle = await screen.findByRole("button", { name: "地図を開く" });
  expect(currentRoom()).toBe("リビング");
  expect(screen.queryByRole("button", { name: "台所へ移る" })).toBeNull();

  await userEvent.click(toggle);
  expect(enterButton("台所")).toBeTruthy();
});

test("部屋を描いていない家でも、間取り図が出る", async () => {
  answer = (url) => {
    if (url.endsWith("/image")) return new Response(new Blob(["image"]));
    return Response.json({ ...MAP, rooms: [] });
  };
  const { container } = openMap();

  await screen.findByRole("button", { name: "2 階" });
  await vi.waitFor(() => expect(container.querySelector("image")).toBeTruthy());
  expect(currentRoom()).toBe("");
});

test("間取り図の無い階にいる間は、地図を隠す", async () => {
  answer = (url) => {
    if (url.endsWith("/properties/7/map/floor-plans/9/image")) {
      return new Response(new Blob(["image"]));
    }
    return Response.json({ ...MAP, floor_plans: [drawPlan(9, -2)] });
  };
  const { container } = openMap();
  await vi.waitFor(() =>
    expect(container.querySelector("image")?.getAttribute("href")).toBe(
      "blob:plan",
    ),
  );
  expect(enterButton("台所")).toBeTruthy();
  // 間取り図の無い 2 階は、選べない
  expect(screen.queryByRole("button", { name: "2 階" })).toBeNull();

  walkTo(1, 2.5);
  expect(container.innerHTML).toBe("");

  walkTo(1, -0.5);
  expect(enterButton("台所")).toBeTruthy();
});

test("床の高さを測っていない家では、何も出さない", async () => {
  const answered = vi.fn(() =>
    Response.json({ floor_heights_m: [], floor_plans: [], rooms: [] }),
  );
  answer = answered;
  const { container } = openMap();

  await vi.waitFor(() => expect(answered).toHaveBeenCalled());
  await act(async () => {});
  expect(container.innerHTML).toBe("");
});

test("読み込めなければ、そう知らせる", async () => {
  answer = () => Response.json({ detail: "見られません" }, { status: 404 });
  openMap();

  expect((await screen.findByRole("alert")).textContent).toBe(
    "地図を読み込めませんでした",
  );
});
