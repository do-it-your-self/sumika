// @vitest-environment jsdom
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { useState } from "react";
import { expect, test } from "vitest";
import { type PenTool, ViewingToolbar } from "../../src/viewing/ViewingToolbar";

function Toolbar() {
  const [pen, setPen] = useState<PenTool>();
  return <ViewingToolbar pen={pen} onPenChange={setPen} />;
}

const button = (name: string | RegExp) =>
  screen.getByRole<HTMLButtonElement>("button", { name });
const isChosen = (name: string) => button(name).ariaPressed === "true";

test("ペンを選ぶと、囲むかメモかを選べ、内見ビューで元に戻る", async () => {
  render(<Toolbar />);
  expect(isChosen("内見ビュー")).toBe(true);
  expect(screen.queryByRole("button", { name: "メモを書く" })).toBeNull();

  await userEvent.click(button("ペン質問・メモ"));
  expect(isChosen("内見ビュー")).toBe(false);
  expect(isChosen("囲んで聞く")).toBe(true);

  await userEvent.click(button("メモを書く"));
  // もう一度押しても、書きかけのメモを消さない
  await userEvent.click(button("ペン質問・メモ"));
  expect(isChosen("メモを書く")).toBe(true);

  await userEvent.click(button("内見ビュー"));
  expect(screen.queryByRole("button", { name: "メモを書く" })).toBeNull();
  expect(button(/壁紙・家具・カメラ/).disabled).toBe(true);
  expect(button(/防犯評価/).disabled).toBe(true);
});
