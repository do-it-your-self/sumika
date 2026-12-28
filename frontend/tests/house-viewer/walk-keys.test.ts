// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  STANDING_STILL,
  type WalkInput,
} from "../../src/house-viewer/viewpoint";
import { listenToWalkKeys } from "../../src/house-viewer/walk-keys";

let input: WalkInput;
let stop: () => void;

beforeEach(() => {
  input = STANDING_STILL;
  stop = listenToWalkKeys((changed) => {
    input = changed;
  });
});

afterEach(() => {
  stop();
});

function send(
  type: string,
  key: Partial<KeyboardEvent> = {},
  target: EventTarget = window,
) {
  target.dispatchEvent(Object.assign(new Event(type, { bubbles: true }), key));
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

test("Shift を押している間だけ走る", () => {
  send("keydown", { code: "KeyW" });
  send("keydown", { code: "ShiftLeft" });
  expect(input).toEqual({ forward: 1, right: 0, turn: 0, isRunning: true });

  send("keyup", { code: "ShiftLeft" });
  expect(input).toEqual({ forward: 1, right: 0, turn: 0 });
});

test("ブラウザーのショートカットでは歩かない", () => {
  send("keydown", { code: "KeyS", ctrlKey: true });
  expect(input).toEqual(STANDING_STILL);
});

test("文字を打つ所で押したキーでは歩かない", () => {
  const question = document.createElement("textarea");
  document.body.append(question);

  send("keydown", { code: "KeyW" }, question);
  expect(input).toEqual(STANDING_STILL);

  send("keydown", { code: "KeyW" }, document.body);
  expect(input).toEqual({ forward: 1, right: 0, turn: 0 });

  // メモのノートの打つ欄は、contenteditable
  const note = document.createElement("div");
  note.setAttribute("contenteditable", "true");
  document.body.append(note);
  send("keydown", { code: "KeyD" }, note);
  expect(input).toEqual({ forward: 1, right: 0, turn: 0 });
});

test("チャットの答えをキーボードで読んでいる間は、矢印キーでは歩かない", () => {
  const answer = document.createElement("button");
  document.body.append(answer);
  // jsdom は、キーボードで選んだかどうかを見分けない
  let isSelectedByKeyboard = true;
  vi.spyOn(answer, "matches").mockImplementation(
    (selector: string) =>
      selector.includes(":focus-visible") && isSelectedByKeyboard,
  );

  answer.focus();
  send("keydown", { code: "ArrowUp" }, answer);
  expect(input).toEqual(STANDING_STILL);

  answer.blur();
  isSelectedByKeyboard = false;
  answer.focus();
  send("keydown", { code: "ArrowUp" }, answer);
  expect(input).toEqual({ forward: 1, right: 0, turn: 0 });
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
