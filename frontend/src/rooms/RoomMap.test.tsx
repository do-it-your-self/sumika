// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { act, cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { RoomInHouse } from "../api";
import { client } from "../api/client.gen";
import type { SplatScene } from "../house-viewer/splat-scene";
import type { Viewpoint } from "../house-viewer/viewpoint";
import { createQueryClient } from "../query-client";
import { RoomMap } from "./RoomMap";

const INTO_KITCHEN = { x: 5, y: -0.5, z: 1, yaw: 0, pitch: 0 };
const INTO_BEDROOM = { x: 1, y: 2.5, z: 1, yaw: 0, pitch: 0 };

const LIVING = drawRoom(1, "リビング", -2, 0, null);
const KITCHEN = drawRoom(2, "台所", -2, 4, INTO_KITCHEN);
const BEDROOM = drawRoom(3, "寝室", 1, 0, INTO_BEDROOM);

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
let answer: () => Response;
let entered: Viewpoint[];
let viewpoint: Viewpoint;
let redraw: () => void;

beforeEach(() => {
  isWide = true;
  answer = () => Response.json([LIVING, KITCHEN, BEDROOM]);
  entered = [];
  viewpoint = { x: 1, y: -0.5, z: 1, yaw: 0, pitch: 0 };
  // jsdom は、画面の幅の条件を持たない
  window.matchMedia = () => ({ matches: isWide }) as MediaQueryList;
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async () => answer(),
  });
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function openMap() {
  const listeners = new Set<() => void>();
  const scene = {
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
      <RoomMap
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
  await screen.findByRole("region", { name: "部屋の地図" });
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
  await screen.findByRole("region", { name: "部屋の地図" });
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

test("部屋が無ければ、何も出さない", async () => {
  const answered = vi.fn(() => Response.json([]));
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
    "部屋の地図を読み込めませんでした",
  );
});
