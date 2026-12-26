// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ComponentProps } from "react";
import { afterEach, expect, test, vi } from "vitest";
import { ViewingMenu } from "../../src/viewing/ViewingMenu";

afterEach(cleanup);

async function openMenu(props: Partial<ComponentProps<typeof ViewingMenu>>) {
  render(
    <ViewingMenu
      eyeHeight={1.3}
      onEyeHeightChange={() => {}}
      lookSensitivity={1}
      onLookSensitivityChange={() => {}}
      quality="medium"
      onQualityChange={() => {}}
      isSwitching={false}
      isSaveFailed={false}
      {...props}
    />,
  );
  expect(screen.queryByRole("slider")).toBeNull();
  await userEvent.click(screen.getByRole("button", { name: "メニューを開く" }));
}

test("メニューを開くと、目の高さを変えられる", async () => {
  const change = vi.fn();
  await openMenu({ onEyeHeightChange: change });
  const slider = screen.getByRole("slider", { name: /目の高さ/ });
  fireEvent.change(slider, { target: { value: "0.9" } });
  expect(change).toHaveBeenCalledWith(0.9);

  // 続けて矢印キーで歩けるように、離したら選ばれていない状態に戻す
  slider.focus();
  fireEvent.pointerUp(slider);
  expect(document.activeElement).toBe(document.body);
});

test("メニューで、視点の感度を変えられる", async () => {
  const change = vi.fn();
  await openMenu({ onLookSensitivityChange: change });
  const slider = screen.getByRole("slider", { name: /視点の感度/ });
  fireEvent.change(slider, { target: { value: "1.7" } });
  expect(change).toHaveBeenCalledWith(1.7);

  slider.focus();
  fireEvent.pointerUp(slider);
  expect(document.activeElement).toBe(document.body);
});

test("メニューで、品質を選べる", async () => {
  const change = vi.fn();
  await openMenu({ onQualityChange: change });
  const chosen = screen.getByRole("button", { name: "中", pressed: true });
  expect(chosen.closest("fieldset")?.textContent).toBe("品質低中高");
  expect(screen.queryByRole("status")).toBeNull();
  expect(screen.queryByRole("alert")).toBeNull();

  await userEvent.click(screen.getByRole("button", { name: "低" }));
  expect(change).toHaveBeenCalledWith("low");
});

test("品質を切り替えている間と、保存できなかったときは、知らせる", async () => {
  await openMenu({ isSwitching: true, isSaveFailed: true });

  expect(screen.getByRole("status").textContent).toContain("切り替えています");
  expect(screen.getByRole("alert").textContent).toContain(
    "保存できませんでした",
  );
});
