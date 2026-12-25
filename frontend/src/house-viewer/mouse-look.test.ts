// @vitest-environment jsdom
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { listenToMouseLook } from "./mouse-look";

let house: HTMLElement;
let button: HTMLElement;
let question: HTMLElement;
let locked: Element | null;
let moves: [number, number][];
let stop: () => void;

// jsdom は、マウスを捕まえられない
function setLocked(element: Element | null) {
  locked = element;
  document.dispatchEvent(new Event("pointerlockchange"));
}

beforeEach(() => {
  locked = null;
  moves = [];
  house = document.createElement("div");
  house.requestPointerLock = async () => setLocked(house);
  button = document.createElement("button");
  question = document.createElement("textarea");
  document.body.replaceChildren(house, button, question);
  Object.defineProperty(document, "pointerLockElement", {
    configurable: true,
    get: () => locked,
  });
  document.exitPointerLock = () => setLocked(null);
  stop = listenToMouseLook(house, {
    onMove: (x, y) => {
      moves.push([x, y]);
    },
    onCapturedChange: () => {},
  });
});

afterEach(() => {
  stop();
});

function send(target: EventTarget, type: string, detail: object = {}) {
  const event = new Event(type, { bubbles: true, cancelable: true });
  target.dispatchEvent(Object.assign(event, detail));
  return event;
}

const press = (target: EventTarget, pointerType = "mouse") =>
  send(target, "pointerdown", { pointerType, button: 0 });

test("家を押すと捕まえ、動かした量を知らせる", () => {
  send(house, "pointermove", { movementX: 9, movementY: 9 });
  press(button);
  expect(locked).toBeNull();

  press(house);
  expect(locked).toBe(house);
  send(house, "pointermove", { movementX: 3, movementY: -2 });
  expect(moves).toEqual([[3, -2]]);
});

test("指で触れても捕まえない", () => {
  press(house, "touch");
  expect(locked).toBeNull();
});

test("Alt を押している間だけ放す", () => {
  press(house);
  const keydown = send(window, "keydown", { key: "Alt" });
  expect(locked).toBeNull();
  expect(keydown.defaultPrevented).toBe(true);

  send(window, "keyup", { key: "Alt" });
  expect(locked).toBe(house);
});

test.each(["pointerdown", "wheel"])(
  "Alt で放している間に画面の物を操作（%s）したら、離しても捕まえない",
  (operation) => {
    press(house);
    send(window, "keydown", { key: "Alt" });
    send(button, operation);
    send(window, "keydown", { key: "Alt" });
    send(window, "keyup", { key: "Alt" });
    expect(locked).toBeNull();

    press(house);
    expect(locked).toBe(house);
  },
);

test("Esc で放したあとは、Alt を押して離しても捕まえない", () => {
  press(house);
  setLocked(null);
  const keydown = send(window, "keydown", { key: "Alt" });
  send(window, "keyup", { key: "Alt" });
  expect(locked).toBeNull();
  expect(keydown.defaultPrevented).toBe(false);
});

test("Alt + Tab でほかのウィンドウへ移ったら、戻っても捕まえない", () => {
  press(house);
  send(window, "keydown", { key: "Alt" });
  send(window, "blur");
  send(window, "keyup", { key: "Alt" });
  expect(locked).toBeNull();
});

test("文字を打つ所が選ばれたら放す", () => {
  press(house);
  question.focus();
  expect(locked).toBeNull();
});

test("ブラウザーに断られても、もう一度押せば捕まえられる", async () => {
  const request = vi
    .spyOn(house, "requestPointerLock")
    .mockRejectedValueOnce(new DOMException("", "SecurityError"));
  press(house);
  await Promise.resolve();
  expect(locked).toBeNull();

  press(house);
  expect(request).toHaveBeenCalledTimes(2);
  expect(locked).toBe(house);
});

test("聞くのをやめたら放す", () => {
  press(house);
  stop();
  expect(locked).toBeNull();
});
