// @vitest-environment jsdom
import { cleanup, renderHook, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { useSplatScene } from "../../src/house-viewer/use-splat-scene";

const scene = vi.hoisted(() => ({
  maxSplats: 0,
  load: vi.fn(),
  limitSplats: vi.fn<(maxSplats: number) => Promise<void>>(),
  dispose: vi.fn(),
}));
vi.mock("../../src/house-viewer/splat-scene", () => ({
  SplatScene: class {
    constructor() {
      // biome-ignore lint/correctness/noConstructorReturn: 呼ばれた記録を 1 つにまとめる
      return scene;
    }
  },
}));

const start = { x: 0, y: 1.5, z: 0, yaw: 0, pitch: 0 };
const fetchSplat = vi.fn(async () => new Response("家"));
let finishSwitching: () => void;

beforeEach(() => {
  scene.load.mockImplementation(async (_bytes, _start, maxSplats) => {
    scene.maxSplats = maxSplats;
  });
  scene.limitSplats.mockImplementation((maxSplats) => {
    scene.maxSplats = maxSplats;
    return new Promise((resolve) => {
      finishSwitching = resolve;
    });
  });
});

afterEach(() => {
  cleanup();
  vi.clearAllMocks();
});

async function openHouse(maxSplats: number) {
  const containerRef = { current: document.createElement("div") };
  const house = renderHook(
    (props) => useSplatScene(containerRef, fetchSplat, start, props.maxSplats),
    { initialProps: { maxSplats } },
  );
  await waitFor(() =>
    expect(house.result.current).toEqual({
      status: "ready",
      scene,
      isSwitching: false,
    }),
  );
  return house;
}

test("上限が替わると、家を読み直さずに粒を選び直し、終わるまで知らせる", async () => {
  const { result, rerender } = await openHouse(100);
  expect(scene.limitSplats).not.toHaveBeenCalled();

  rerender({ maxSplats: 30 });
  expect(result.current).toHaveProperty("isSwitching", true);
  await waitFor(() => expect(scene.limitSplats).toHaveBeenCalledWith(30));
  expect(result.current).toHaveProperty("isSwitching", true);
  finishSwitching();

  await waitFor(() =>
    expect(result.current).toHaveProperty("isSwitching", false),
  );
  expect(fetchSplat).toHaveBeenCalledTimes(1);
  expect(scene.dispose).not.toHaveBeenCalled();
});

test("続けて替わったら、最後の上限になるまで知らせる", async () => {
  const { result, rerender } = await openHouse(100);

  rerender({ maxSplats: 30 });
  await waitFor(() => expect(scene.limitSplats).toHaveBeenCalledWith(30));
  const finishFirst = finishSwitching;
  rerender({ maxSplats: 100 });
  await waitFor(() => expect(scene.limitSplats).toHaveBeenCalledWith(100));
  finishFirst();
  await Promise.resolve();
  expect(result.current).toHaveProperty("isSwitching", true);

  finishSwitching();
  await waitFor(() =>
    expect(result.current).toHaveProperty("isSwitching", false),
  );
});
