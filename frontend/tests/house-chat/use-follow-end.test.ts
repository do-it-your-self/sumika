// @vitest-environment jsdom
import { cleanup, renderHook } from "@testing-library/react";
import { afterEach, expect, test, vi } from "vitest";
import { useFollowEnd } from "../../src/house-chat/use-follow-end";

const HEIGHT = 100;

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

/** 高さ 100 の一覧。中身の高さと、質問の数を変えられる。 */
function openList() {
  const list = document.createElement("div");
  const listRef = { current: list };
  Object.defineProperty(list, "clientHeight", {
    value: HEIGHT,
    configurable: true,
  });

  function show(contentHeight: number, questions: number, earlier = 0) {
    Object.defineProperty(list, "scrollHeight", {
      value: contentHeight,
      configurable: true,
    });
    return { contentHeight, questions, earlier };
  }
  const { rerender } = renderHook(
    ({ contentHeight, questions, earlier }) =>
      useFollowEnd(listRef, contentHeight, questions, earlier),
    { initialProps: show(HEIGHT, 0) },
  );
  return {
    list,
    change: (contentHeight: number, questions: number, earlier?: number) =>
      rerender(show(contentHeight, questions, earlier)),
  };
}

test("一番下にいる間は、増えた中身を追う", () => {
  const { list, change } = openList();
  change(500, 1);
  change(600, 1);
  expect(list.scrollTop).toBe(500);
});

test("上に戻ったら、scroll イベントが届く前に中身が増えても動かさない", () => {
  const { list, change } = openList();
  change(500, 1);
  list.scrollTop = 200;
  change(600, 1);
  change(700, 1);
  expect(list.scrollTop).toBe(200);

  list.scrollTop = 600;
  change(800, 1);
  expect(list.scrollTop).toBe(700);
});

test("次の質問をしたら、上に戻っていても一番下まで送る", () => {
  const { list, change } = openList();
  change(500, 1);
  list.scrollTop = 0;
  change(600, 2);
  expect(list.scrollTop).toBe(500);
});

test("上に前の分が足されたら、読んでいた所を動かさない", () => {
  const { list, change } = openList();
  change(500, 0, 1);
  list.scrollTop = 30;
  change(800, 0, 2);
  expect(list.scrollTop).toBe(330);
});

test("一覧が縮んでも、一番下にいたら、一番下のままにする", () => {
  let resize = () => {};
  vi.stubGlobal(
    "ResizeObserver",
    class {
      constructor(callback: () => void) {
        resize = callback;
      }
      observe() {}
      disconnect() {}
    },
  );
  const { list, change } = openList();
  change(500, 1);
  Object.defineProperty(list, "clientHeight", { value: 60 });
  resize();
  expect(list.scrollTop).toBe(440);
});
