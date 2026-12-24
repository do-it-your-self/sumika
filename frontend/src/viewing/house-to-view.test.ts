import { afterEach, expect, test, vi } from "vitest";
import { getHouseToView } from "./house-to-view";

afterEach(() => {
  vi.unstubAllEnvs();
});

test("環境変数で渡した家と、最初に立つ位置を返す", () => {
  vi.stubEnv("VITE_SCAN_KEY", "sample-house");
  vi.stubEnv("VITE_SPLAT_URL", "/house.sog");
  vi.stubEnv(
    "VITE_START_VIEWPOINT",
    '{"x":1,"y":1.5,"z":2,"yaw":0.5,"pitch":0}',
  );

  expect(getHouseToView()).toEqual({
    scanKey: "sample-house",
    splatUrl: "/house.sog",
    start: { x: 1, y: 1.5, z: 2, yaw: 0.5, pitch: 0 },
  });
});

test("設定が足りなければ、何を設定するかを例外で知らせる", () => {
  vi.stubEnv("VITE_SCAN_KEY", "sample-house");
  vi.stubEnv("VITE_SPLAT_URL", "/house.sog");
  vi.stubEnv("VITE_START_VIEWPOINT", "");

  expect(getHouseToView).toThrow("VITE_START_VIEWPOINT");
});
