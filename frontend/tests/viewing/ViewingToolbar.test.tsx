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
      chatPlaceRef={() => {}}
    />
  );
}

const button = (name: string) =>
  screen.getByRole<HTMLButtonElement>("button", { name });
const isChosen = (name: string) => button(name).ariaPressed === "true";

test("ペンと壁紙・家具は、どちらか片方だけを選べる", async () => {
  render(<Toolbar />);
  await userEvent.click(button("ペン質問・メモ"));
  await userEvent.click(button("壁紙・家具・カメラ"));

  expect(isChosen("ペン質問・メモ")).toBe(false);
  expect(isChosen("壁紙・家具・カメラ")).toBe(true);
});

test("道具は、もう一度押すと歩く状態に戻り、まだ使えない道具は選べない", async () => {
  render(<Toolbar />);
  expect(isChosen("ペン質問・メモ")).toBe(false);

  await userEvent.click(button("ペン質問・メモ"));
  expect(isChosen("ペン質問・メモ")).toBe(true);

  await userEvent.click(button("ペン質問・メモ"));
  expect(isChosen("ペン質問・メモ")).toBe(false);

  await userEvent.click(button("壁紙・家具・カメラ"));
  await userEvent.click(button("壁紙・家具・カメラ"));
  expect(isChosen("壁紙・家具・カメラ")).toBe(false);

  expect(button("防犯評価").disabled).toBe(true);
});
