// @vitest-environment jsdom
import { fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { expect, test, vi } from "vitest";
import { ViewingMenu } from "../../src/viewing/ViewingMenu";

test("メニューを開くと、目の高さを変えられる", async () => {
  const change = vi.fn();
  render(<ViewingMenu eyeHeight={1.3} onEyeHeightChange={change} />);
  expect(screen.queryByRole("slider")).toBeNull();

  await userEvent.click(screen.getByRole("button", { name: "メニューを開く" }));
  const slider = screen.getByRole("slider", { name: /目の高さ/ });
  fireEvent.change(slider, { target: { value: "0.9" } });
  expect(change).toHaveBeenCalledWith(0.9);

  // 続けて矢印キーで歩けるように、離したら選ばれていない状態に戻す
  slider.focus();
  fireEvent.pointerUp(slider);
  expect(document.activeElement).toBe(document.body);
});
