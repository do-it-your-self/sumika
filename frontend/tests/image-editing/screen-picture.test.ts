import { expect, test } from "vitest";
import { choosePictureSize } from "../../src/image-editing/screen-picture";

test("16:9 の画面なら 1536×864 にする", () => {
  expect(choosePictureSize(1920 / 1080)).toEqual({ width: 1536, height: 864 });
});

test.each([
  ["横長のパソコン", 1440 / 780],
  ["正方形", 1],
  ["縦長のスマートフォン", 375 / 812],
  ["横にしたスマートフォン", 812 / 375],
  ["3 倍より横長", 5],
  ["3 倍より縦長", 0.2],
])("%sの画面でも、作れる大きさの中から近い縦横比を選ぶ", (_name, aspect) => {
  const { width, height } = choosePictureSize(aspect);

  expect([width % 16, height % 16]).toEqual([0, 0]);
  expect(width * height).toBeGreaterThanOrEqual(655_360);
  expect(width * height).toBeLessThanOrEqual(8_294_400);
  const ratio = width / height;
  expect(ratio).toBeGreaterThanOrEqual(1 / 3);
  expect(ratio).toBeLessThanOrEqual(3);
  const wanted = Math.min(Math.max(aspect, 1 / 3), 3);
  expect(Math.abs(ratio / wanted - 1)).toBeLessThan(0.005);
});
