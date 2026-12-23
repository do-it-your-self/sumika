import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { STANDING_STILL, type WalkInput } from "./viewpoint";
import { listenToWalkKeys } from "./walk-keys";

let input: WalkInput;
let stop: () => void;

beforeEach(() => {
  vi.stubGlobal("window", new EventTarget());
  input = STANDING_STILL;
  stop = listenToWalkKeys((changed) => {
    input = changed;
  });
});

afterEach(() => {
  stop();
  vi.unstubAllGlobals();
});

function send(type: string, key: Partial<KeyboardEvent> = {}) {
  window.dispatchEvent(Object.assign(new Event(type), key));
}

test("押している間だけ歩く", () => {
  send("keydown", { code: "KeyW" });
  expect(input).toEqual({ forward: 1, right: 0, turn: 0 });

  send("keyup", { code: "KeyW" });
  expect(input).toEqual(STANDING_STILL);
});

test("2 つのキーを合わせて斜めに歩く", () => {
  send("keydown", { code: "KeyW" });
  send("keydown", { code: "KeyD" });
  expect(input).toEqual({ forward: 1, right: 1, turn: 0 });
});

test("ブラウザーのショートカットでは歩かない", () => {
  send("keydown", { code: "KeyS", ctrlKey: true });
  expect(input).toEqual(STANDING_STILL);
});

test("ほかのウィンドウへ移ったら止まる", () => {
  send("keydown", { code: "ArrowUp" });
  send("blur");
  expect(input).toEqual(STANDING_STILL);
});

test("聞くのをやめたら、キーを押しても歩かない", () => {
  stop();
  send("keydown", { code: "KeyW" });
  expect(input).toEqual(STANDING_STILL);
});
