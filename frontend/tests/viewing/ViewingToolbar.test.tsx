// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { afterEach, expect, test } from "vitest";
import {
  type ViewingTool,
  ViewingToolbar,
} from "../../src/viewing/ViewingToolbar";

afterEach(cleanup);

function Toolbar() {
  const [chosen, setChosen] = useState<ViewingTool>();
  return (
    <ViewingToolbar
      chosen={chosen}
      onChoose={setChosen}
      onOpenMemos={() => {}}
      chatPlaceRef={() => {}}
    />
  );
}

const button = (name: string) =>
  screen.getByRole<HTMLButtonElement>("button", { name });
const isChosen = (name: string) => button(name).ariaPressed === "true";

test("メモの一覧は、ペンメモのすぐ右に置く", () => {
  render(<Toolbar />);
  const names = screen
    .getAllByRole("button")
    .map((one) => one.getAttribute("aria-label"));

  expect(names.slice(0, 2)).toEqual(["ペンメモ", "メモの一覧"]);
});

test("ペンと壁紙・家具は、どちらか片方だけを選べる", async () => {
  render(<Toolbar />);
  await userEvent.click(button("ペンメモ"));
  await userEvent.click(button("壁紙・家具・カメラ"));

  expect(isChosen("ペンメモ")).toBe(false);
  expect(isChosen("壁紙・家具・カメラ")).toBe(true);
});

test("道具は、もう一度押すと歩く状態に戻り、まだ使えない道具は選べない", async () => {
  render(<Toolbar />);
  expect(isChosen("ペンメモ")).toBe(false);

  await userEvent.click(button("ペンメモ"));
  expect(isChosen("ペンメモ")).toBe(true);

  await userEvent.click(button("ペンメモ"));
  expect(isChosen("ペンメモ")).toBe(false);

  await userEvent.click(button("壁紙・家具・カメラ"));
  await userEvent.click(button("壁紙・家具・カメラ"));
  expect(isChosen("壁紙・家具・カメラ")).toBe(false);

  expect(button("防犯評価").disabled).toBe(true);
});
