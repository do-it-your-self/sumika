// @vitest-environment jsdom
import { cleanup, fireEvent, render } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { SplatScene } from "../../src/house-viewer/splat-scene";
import { type Viewpoint, walk } from "../../src/house-viewer/viewpoint";
import { WalkControls } from "../../src/house-viewer/WalkControls";

vi.mock("../../src/ground/ground-map", () => ({ GroundMap: class {} }));
vi.mock("../../src/ground/walker", () => ({
  Walker: class {
    stand() {}
    step = walk;
  },
}));

const start: Viewpoint = { x: 0, y: 1.3, z: 0, yaw: 0, pitch: 0 };
let canvas: HTMLCanvasElement;
let viewpointRef: { current: Viewpoint };
let passSecond: () => void;
let show: (lookSensitivity: number) => void;

beforeEach(() => {
  canvas = document.createElement("canvas");
  canvas.setPointerCapture = () => {};
  viewpointRef = { current: start };
  const scene = {
    canvas,
    radiansPerPixel: 0.01,
    animate(move: (seconds: number) => Viewpoint) {
      passSecond = () => move(1);
      return () => {};
    },
  } as unknown as SplatScene;
  const controls = (lookSensitivity: number) => (
    <WalkControls
      scene={scene}
      start={start}
      viewpointRef={viewpointRef}
      eyeHeight={1.3}
      lookSensitivity={lookSensitivity}
      isHeld={false}
    />
  );
  // マウスを捕まえられるブラウザーにする
  Element.prototype.requestPointerLock = async () => {};
  const { rerender } = render(controls(1));
  show = (lookSensitivity) => rerender(controls(lookSensitivity));
});

afterEach(() => {
  Reflect.deleteProperty(document, "pointerLockElement");
  cleanup();
  Reflect.deleteProperty(Element.prototype, "requestPointerLock");
});

function moved(operate: () => void): Viewpoint {
  viewpointRef.current = start;
  operate();
  return viewpointRef.current;
}

function dragByFinger() {
  const finger = { pointerId: 1, pointerType: "touch", button: 0 };
  fireEvent.pointerDown(canvas, { ...finger, clientX: 0, clientY: 0 });
  fireEvent.pointerMove(canvas, { ...finger, clientX: 10, clientY: -5 });
  fireEvent.lostPointerCapture(canvas, finger);
}

function moveMouse() {
  Object.defineProperty(document, "pointerLockElement", {
    configurable: true,
    value: canvas,
  });
  const move = new Event("pointermove");
  Object.assign(move, { movementX: 10, movementY: -5 });
  canvas.dispatchEvent(move);
}

function hold(code: string) {
  fireEvent.keyDown(window, { code });
  passSecond();
  fireEvent.keyUp(window, { code });
}

test.each([
  ["マウス", moveMouse],
  ["指", dragByFinger],
  ["左の矢印キー", () => hold("ArrowLeft")],
])("感度を変えると、%s で向きが変わる量に、すぐ効く", (_, operate) => {
  const usual = moved(operate);
  expect(usual.yaw).not.toBe(0);

  show(2);

  const { yaw, pitch } = moved(operate);
  expect(yaw).toBeCloseTo(usual.yaw * 2);
  expect(pitch).toBeCloseTo(usual.pitch * 2);
});

test("感度を変えても、歩く速さは変わらない", () => {
  const usual = moved(() => hold("KeyW"));
  show(3);
  expect(moved(() => hold("KeyW"))).toEqual(usual);
  expect(usual.z).toBeLessThan(0);
});
