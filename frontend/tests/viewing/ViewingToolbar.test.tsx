// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, test } from "vitest";
import { ViewingToolbar } from "../../src/viewing/ViewingToolbar";

function Toolbar() {
  const [isPenChosen, setIsPenChosen] = useState(false);
  return (
    <ViewingToolbar isPenChosen={isPenChosen} onPenChange={setIsPenChosen} />
  );
}

const button = (name: string | RegExp) =>
  screen.getByRole<HTMLButtonElement>("button", { name });
const isChosen = (name: string) => button(name).ariaPressed === "true";

test("ペンと内見ビューを切り替えられ、まだ使えない道具は選べない", async () => {
  render(<Toolbar />);
  expect(isChosen("内見ビュー")).toBe(true);

  await userEvent.click(button("ペン質問・メモ"));
  expect(isChosen("内見ビュー")).toBe(false);
  expect(isChosen("ペン質問・メモ")).toBe(true);

  await userEvent.click(button("内見ビュー"));
  expect(isChosen("内見ビュー")).toBe(true);
  expect(button(/壁紙・家具・カメラ/).disabled).toBe(true);
  expect(button(/防犯評価/).disabled).toBe(true);
});
