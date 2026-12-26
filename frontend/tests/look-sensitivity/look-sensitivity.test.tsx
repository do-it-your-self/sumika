// @vitest-environment jsdom
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";
import { LookSensitivityField } from "../../src/look-sensitivity/LookSensitivityField";
import { readSensitivity } from "../../src/look-sensitivity/sensitivity";

afterEach(() => {
  cleanup();
  localStorage.clear();
});

test("何も選んでいなければ 1 倍で、変えるとブラウザーに保存する", () => {
  render(<LookSensitivityField />);
  const slider = screen.getByRole("slider", { name: /視点の感度/ });
  expect(slider).toHaveProperty("value", "1");

  fireEvent.change(slider, { target: { value: "0.4" } });

  expect(screen.getByText("0.4 倍")).toBeTruthy();
  expect(readSensitivity()).toBe(0.4);
});

test.each(["", "速い", "0", "-1", "99", "Infinity"])(
  "保存してある値が %j なら、ふつうの感度にする",
  (saved) => {
    localStorage.setItem("look-sensitivity", saved);
    expect(readSensitivity()).toBe(1);
  },
);
