import { beforeEach, expect, test } from "vitest";
import { listenToDrag } from "../../src/house-viewer/drag";

let element: HTMLElement;
let moves: [number, number][];

beforeEach(() => {
  element = Object.assign(new EventTarget(), {
    setPointerCapture() {},
  }) as unknown as HTMLElement;
  moves = [];
  const isTouch = (event: PointerEvent) => event.pointerType === "touch";
  listenToDrag(element, isTouch, (x, y) => {
    moves.push([x, y]);
  });
});

function send(type: string, pointer: Partial<PointerEvent> = {}) {
  element.dispatchEvent(
    Object.assign(new Event(type), {
      pointerId: 1,
      pointerType: "touch",
      button: 0,
      clientX: 0,
      clientY: 0,
      ...pointer,
    }),
  );
}

test("押したまま動かした分だけ知らせる", () => {
  send("pointermove", { clientX: 5 });
  send("pointerdown", { clientX: 10, clientY: 10 });
  send("pointermove", { clientX: 13, clientY: 8 });
  send("pointermove", { clientX: 14, clientY: 8 });
  expect(moves).toEqual([
    [3, -2],
    [1, 0],
  ]);
});

test("離したら終わる", () => {
  send("pointerdown");
  send("lostpointercapture");
  send("pointermove", { clientX: 5 });
  expect(moves).toEqual([]);
});

test("2 本目の指では動かない", () => {
  send("pointerdown");
  send("pointerdown", { pointerId: 2, clientX: 100 });
  send("pointermove", { pointerId: 2, clientX: 120 });
  send("lostpointercapture", { pointerId: 2 });
  send("pointermove", { clientX: 4 });
  expect(moves).toEqual([[4, 0]]);
});

test("右ボタンでは動かない", () => {
  send("pointerdown", { button: 2 });
  send("pointermove", { clientX: 5 });
  expect(moves).toEqual([]);
});

test("選ばなかった種類のポインターでは動かない", () => {
  send("pointerdown", { pointerType: "mouse" });
  send("pointermove", { pointerType: "mouse", clientX: 5 });
  expect(moves).toEqual([]);
});
