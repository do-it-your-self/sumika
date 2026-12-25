import { PerspectiveCamera } from "three";
import { expect, test } from "vitest";
import { covers, widenView } from "../../src/house-viewer/view-range";

const CLIP = 1.4;

/** 原点で yaw だけ左を向き、z へ back だけ下がったカメラ。 */
function cameraAt({ yaw = 0, pitch = 0, x = 0, back = 0, aspect = 16 / 9 }) {
  const camera = new PerspectiveCamera(60, aspect, 0.05, 100);
  camera.rotation.order = "YXZ";
  camera.rotation.set(pitch, yaw, 0);
  camera.position.set(x, 0, back);
  return camera;
}

const range = widenView(cameraAt({}), CLIP);

test("少し見回したり歩いたりしても、視界は範囲に入っている", () => {
  expect(covers(range, cameraAt({}), CLIP)).toBe(true);
  expect(covers(range, cameraAt({ yaw: 0.15 }), CLIP)).toBe(true);
  expect(covers(range, cameraAt({ pitch: -0.15 }), CLIP)).toBe(true);
  expect(covers(range, cameraAt({ back: 0.3 }), CLIP)).toBe(true);
  expect(covers(range, cameraAt({ x: 0.3 }), CLIP)).toBe(true);
});

test("大きく見回したり、離れたりすると、範囲から外れる", () => {
  expect(covers(range, cameraAt({ yaw: 0.6 }), CLIP)).toBe(false);
  expect(covers(range, cameraAt({ yaw: Math.PI }), CLIP)).toBe(false);
  expect(covers(range, cameraAt({ pitch: 0.6 }), CLIP)).toBe(false);
  expect(covers(range, cameraAt({ back: 1 }), CLIP)).toBe(false);
});

test("横に長い画面に変わると、範囲から外れる", () => {
  expect(covers(range, cameraAt({ aspect: 4 }), CLIP)).toBe(false);
});
