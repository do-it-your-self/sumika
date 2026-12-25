import { expect, test } from "vitest";
import { lookByDrag } from "../../src/house-viewer/drag-look";

const FROM = { x: 0, y: 1.3, z: 0, yaw: 0, pitch: 0 };

test("指では、動かした方へ顔が向く", () => {
  const drag = { movedX: 10, movedY: -20, pointerType: "touch" };
  const { yaw, pitch } = lookByDrag(FROM, drag, 0.01);
  // yaw は左が正、pitch は上が正
  expect(yaw).toBeCloseTo(-0.1);
  expect(pitch).toBeCloseTo(0.2);
});

test("マウスでは、景色が動かした方へ付いてくる", () => {
  const drag = { movedX: 10, movedY: -20, pointerType: "mouse" };
  const { yaw, pitch } = lookByDrag(FROM, drag, 0.01);
  expect(yaw).toBeCloseTo(0.1);
  expect(pitch).toBeCloseTo(-0.2);
});
