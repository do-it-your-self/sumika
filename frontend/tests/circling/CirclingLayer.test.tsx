// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { useState } from "react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { CircledPlace, ObjectSummary } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { CirclingLayer } from "../../src/circling/CirclingLayer";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import { createQueryClient } from "../../src/query-client";

// 画面の真ん中に、高さの半分の大きさで見える
const SHELF: ObjectSummary = {
  id: 3,
  entity_id: 3,
  local_id: 3,
  label: { label_id: 1, name: "shelf", ja: "棚", kind: "object" },
  splat_count: 1,
  box_min: [-0.25, -0.25, 0],
  box_max: [0.25, 0.25, 0],
  thumbnail_photo_id: null,
  opening: null,
};
const SCENE = {
  viewpoint: { x: 1, y: 1.5, z: 2, yaw: 0, pitch: 0 },
  canvas: { height: 1080 },
  locate: ([x, y]: number[]) => ({ at: [x, -y], distance: 2 }),
  // 棚は、画面の真ん中だけに見える
  findSurface: ([[x]]: number[][]) => ({
    point: [x, 0, 0],
    splats: [[7, 0.6]],
  }),
} as unknown as SplatScene;

const writeMemo = vi.fn<(place: CircledPlace) => void>();
/** 何を囲んだかの答えを、呼ぶまで届けない */
let holdAnswer: boolean;
let sendAnswer: () => void;

beforeEach(() => {
  writeMemo.mockClear();
  holdAnswer = false;
  // jsdom は、大きさも、指を追うことも、canvas も持たない
  vi.spyOn(Element.prototype, "getBoundingClientRect").mockReturnValue(
    new DOMRect(0, 0, 200, 100),
  );
  Element.prototype.setPointerCapture = () => {};
  vi.spyOn(HTMLCanvasElement.prototype, "getContext").mockReturnValue(null);
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.method === "GET") return Response.json([SHELF]);
      const { surface } = await request.json();
      if (holdAnswer) {
        await new Promise<void>((resolve) => {
          sendAnswer = resolve;
        });
      }
      if (surface[0] === 0) return Response.json(SHELF);
      return Response.json(null);
    },
  });
  render(
    <QueryClientProvider client={createQueryClient()}>
      <House />
    </QueryClientProvider>,
  );
});
afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function House() {
  const [isCircling, setIsCircling] = useState(false);
  return (
    <>
      <button type="button" onClick={() => setIsCircling(true)}>
        ペン
      </button>
      {/* 画面では、ツールバーのペンをもう一度押すと呼ばれる */}
      <button type="button" onClick={() => setIsCircling(false)}>
        ペンをやめる
      </button>
      {isCircling && (
        <CirclingLayer scanKey="sample" scene={SCENE} onWriteMemo={writeMemo} />
      )}
    </>
  );
}

const click = (name: string) =>
  fireEvent.click(screen.getByRole("button", { name }));

/** 画面は、幅が 200、高さが 100。 */
function drawLine(from: [number, number], to: [number, number]) {
  const paper = screen.getByRole("img", { name: "物を囲む所" });
  const pointer = { pointerId: 1 };
  fireEvent.pointerDown(paper, {
    ...pointer,
    clientX: from[0],
    clientY: from[1],
  });
  fireEvent.pointerMove(paper, { ...pointer, clientX: to[0], clientY: to[1] });
  fireEvent.lostPointerCapture(paper, pointer);
}

/** 何を囲んだかの答えが届くのを待つ。 */
const wait = () => act(() => new Promise((resolve) => setTimeout(resolve, 20)));

test("ペンを使っている間は、囲むように案内する", () => {
  const guide = "メモを残したい場所をペンで囲んでください";
  expect(screen.queryByText(guide)).toBeNull();

  click("ペン");
  expect(screen.getByText(guide)).toBeTruthy();

  click("ペンをやめる");
  expect(screen.queryByText(guide)).toBeNull();
});

test("囲むと、選ばずに、その物のメモを開く", async () => {
  click("ペン");
  drawLine([75, 25], [125, 75]);
  await wait();

  expect(writeMemo).toHaveBeenCalledExactlyOnceWith({
    line: [
      [-0.25, -0.25],
      [0.25, 0.25],
    ],
    object: { object_id: 3, name: "棚" },
  });
  expect(screen.queryByRole("button", { name: "メモを残す" })).toBeNull();
});

test("物でない所を囲むと、物の無いメモを開く", async () => {
  click("ペン");
  drawLine([10, 10], [20, 20]);
  await wait();

  expect(writeMemo.mock.calls[0][0].object).toBeNull();
});

test("触れただけの点では、メモを開かない", async () => {
  click("ペン");
  drawLine([50, 50], [50, 50]);
  await wait();

  expect(writeMemo).not.toHaveBeenCalled();
});

test("囲んだ物を調べている間に線を引いても、メモは 1 回だけ開く", async () => {
  click("ペン");
  drawLine([75, 25], [125, 75]);
  drawLine([10, 10], [20, 20]);
  await wait();

  expect(writeMemo).toHaveBeenCalledOnce();
  expect(writeMemo.mock.calls[0][0].object?.name).toBe("棚");
});

test("囲んだ物を調べている間にペンをやめたら、メモを開かない", async () => {
  holdAnswer = true;
  click("ペン");
  drawLine([75, 25], [125, 75]);
  await wait();

  click("ペンをやめる");
  sendAnswer();
  await wait();

  expect(writeMemo).not.toHaveBeenCalled();
});
