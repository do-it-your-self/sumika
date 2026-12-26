// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import {
  readViewingQuality,
  writeViewingQuality,
} from "../../src/authentication/cognito";
import { skipsLogin } from "../../src/authentication/development-login";
import { MyPageButton } from "../../src/home/MyPageButton";
import { createQueryClient } from "../../src/query-client";

vi.mock("../../src/authentication/cognito");
vi.mock("../../src/authentication/development-login");

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

const user = userEvent.setup();

beforeEach(() => {
  vi.mocked(skipsLogin).mockReturnValue(false);
  vi.mocked(readViewingQuality).mockResolvedValue(undefined);
  vi.mocked(writeViewingQuality).mockResolvedValue();
});

afterEach(() => {
  cleanup();
  localStorage.clear();
  vi.resetAllMocks();
});

const press = async (name: string) =>
  user.click(await screen.findByRole("button", { name }));

async function openSettings() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MyPageButton user={{ email: "person@example.com", isCompany: false }} />
    </QueryClientProvider>,
  );
  await press("マイページ");
  await press("設定");
  await waitFor(() =>
    expect(screen.getByRole("group")).toHaveProperty("disabled", false),
  );
}

const choice = (name: RegExp) => screen.getByRole("radio", { name });

test("設定に、低・中・高を点の数と出し、選んでいなければ中にする", async () => {
  await openSettings();

  expect(
    screen
      .getAllByRole("radio")
      .map((radio) => radio.parentElement?.textContent),
  ).toEqual(["低30 万点", "中100 万点", "高300 万点"]);
  expect(choice(/中/)).toHaveProperty("checked", true);
});

test("選ぶと、アカウントに保存する。開き直しても、選んだままになる", async () => {
  await openSettings();

  await user.click(choice(/低/));
  expect(vi.mocked(writeViewingQuality).mock.calls[0][0]).toBe("low");
  await press("閉じる");
  await press("マイページ");
  vi.mocked(readViewingQuality).mockResolvedValue("low");
  await press("設定");

  expect(choice(/低/)).toHaveProperty("checked", true);
});

test("続けて選んだら、順に保存し、最後に選んだものを残す", async () => {
  const finish: (() => void)[] = [];
  vi.mocked(writeViewingQuality).mockImplementation(
    () => new Promise((resolve) => finish.push(resolve)),
  );
  await openSettings();

  await user.click(choice(/低/));
  await user.click(choice(/高/));
  expect(choice(/高/)).toHaveProperty("checked", true);
  expect(writeViewingQuality).toHaveBeenCalledTimes(1);

  finish[0]();
  await waitFor(() => expect(writeViewingQuality).toHaveBeenCalledTimes(2));
  finish[1]();
  await waitFor(() => expect(choice(/高/)).toHaveProperty("checked", true));
  expect(vi.mocked(writeViewingQuality).mock.calls[1][0]).toBe("high");
});

test("保存できなければ、知らせて、前の品質に戻す", async () => {
  vi.mocked(readViewingQuality).mockResolvedValue("high");
  vi.mocked(writeViewingQuality).mockRejectedValue(new Error("つながらない"));
  await openSettings();

  await user.click(choice(/低/));

  expect((await screen.findByRole("alert")).textContent).toContain(
    "保存できませんでした",
  );
  expect(choice(/高/)).toHaveProperty("checked", true);
});

test("知らない値が保存してあれば、中にする", async () => {
  vi.mocked(readViewingQuality).mockResolvedValue("toString");
  await openSettings();

  expect(choice(/中/)).toHaveProperty("checked", true);
});

test("ログインを飛ばしているときは、このブラウザーに覚える", async () => {
  vi.mocked(skipsLogin).mockReturnValue(true);
  await openSettings();

  await user.click(choice(/低/));
  cleanup();
  await openSettings();

  expect(choice(/低/)).toHaveProperty("checked", true);
  expect(readViewingQuality).not.toHaveBeenCalled();
  expect(writeViewingQuality).not.toHaveBeenCalled();
});

test("設定からマイページに戻れて、開き直すとマイページから始まる", async () => {
  await openSettings();

  await press("マイページに戻る");
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "設定" }),
  );
  await press("設定");
  await press("閉じる");
  await press("マイページ");

  expect(screen.queryByRole("radio")).toBeNull();
  expect(screen.getByRole("button", { name: "設定" })).toBeTruthy();
});
