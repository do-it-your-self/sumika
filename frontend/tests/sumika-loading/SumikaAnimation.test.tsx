// @vitest-environment jsdom
import { cleanup, render } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { SumikaAnimation } from "../../src/sumika-loading/SumikaAnimation";

let now: number;
let animation: { startTime: number | null };

beforeEach(() => {
  animation = { startTime: null };
  // jsdom には getAnimations が無いので、アニメーションを 1 つ持つことにする
  Object.defineProperty(SVGElement.prototype, "getAnimations", {
    configurable: true,
    value: () => [animation],
  });
  vi.spyOn(performance, "now").mockImplementation(() => now);
});

afterEach(async () => {
  cleanup();
  // 表示が無くなった後の後始末を待つ
  await Promise.resolve();
  vi.restoreAllMocks();
  Reflect.deleteProperty(SVGElement.prototype, "getAnimations");
});

test("ページを開いてから時間がたっていても、表示が出た時を始まりにする", () => {
  now = 20_400;
  render(<SumikaAnimation />);

  expect(animation.startTime).toBe(20_400);
});

test("読み込みの段階が進んで作り直されても、続きから流す", () => {
  now = 1_000;
  const { rerender } = render(<SumikaAnimation key="viewing" />);

  now = 2_500;
  rerender(<SumikaAnimation key="house" />);

  expect(animation.startTime).toBe(1_000);
});

test("読み込みが終わった後の次の読み込みは、最初から流す", async () => {
  now = 1_000;
  render(<SumikaAnimation />).unmount();
  await Promise.resolve();

  now = 9_000;
  render(<SumikaAnimation />);

  expect(animation.startTime).toBe(9_000);
});
