// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { NewProperty, PropertyDetail } from "../api";
import { client } from "../api/client.gen";
import { createQueryClient } from "../query-client";
import { CompanyPage } from "./CompanyPage";
import { NewPropertyPage } from "./NewPropertyPage";

const user = userEvent.setup();
let saved: PropertyDetail[];
let refusal: Response | undefined;
/** API が受け取った、登録する物件 */
const received = vi.fn<(property: NewProperty) => void>();

/** 登録と一覧の API の代わり。 */
async function answer(request: Request) {
  if (request.url.endsWith("/showable-scans")) {
    return Response.json([
      { splat_file_id: 9, splat_file_name: "b.sog", scan_name: "見本の家 2" },
      { splat_file_id: 7, splat_file_name: "a.sog", scan_name: "見本の家 1" },
    ]);
  }
  if (request.method === "GET") return Response.json(saved);
  const property: NewProperty = await request.json();
  received(property);
  if (refusal) return refusal;
  const registered = { ...property, id: 1, scans: [] };
  saved = [registered];
  return Response.json(registered, { status: 201 });
}

beforeEach(() => {
  saved = [];
  refusal = undefined;
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: (request) => answer(request as Request),
  });
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company"]}>
        <Routes>
          <Route path="/company" element={<CompanyPage />} />
          <Route path="/company/properties/new" element={<NewPropertyPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

async function openForm() {
  await user.click(await screen.findByRole("link", { name: "物件を登録する" }));
  await user.type(screen.getByLabelText("物件名"), "見本レジデンス 101");
  await user.type(screen.getByLabelText("住所"), "見本県見本市 1-2-3");
  await user.type(screen.getByLabelText("間取り"), "2LDK");
  await user.type(screen.getByLabelText("広さ（㎡）"), "64.8");
}

async function choose(scan: RegExp, label: string) {
  await user.click(await screen.findByRole("checkbox", { name: scan }));
  const names = screen.getAllByLabelText("内見の画面に出す名前");
  const empty = names.find((input) => (input as HTMLInputElement).value === "");
  if (!empty) throw new Error("名前の入力欄が増えていない");
  await user.type(empty, label);
}

const register = () => screen.getByRole("button", { name: "登録する" });

test("登録すると、一覧に戻って、登録した物件が出る", async () => {
  expect(await screen.findByText("登録した物件はまだありません")).toBeTruthy();
  await openForm();
  await choose(/見本の家 1/, "家の中");

  await user.click(register());

  expect(await screen.findByText("見本レジデンス 101")).toBeTruthy();
  expect(screen.getByText("賃貸 価格未定")).toBeTruthy();
  expect(screen.getByText("非公開")).toBeTruthy();
  expect(received.mock.calls[0][0].scans).toEqual([
    { splat_file_id: 7, label: "家の中", is_default: true },
  ]);
});

test("最初に見せるスキャンは選び直せて、外したら、残りの 1 つに戻る", async () => {
  await openForm();
  await choose(/見本の家 1/, "家の中");
  expect(screen.queryByRole("radio", { name: "最初に見せる" })).toBeNull();
  await choose(/見本の家 2/, "家の外");

  const [second, first] = screen.getAllByRole("radio", {
    name: "最初に見せる",
  });
  expect(first).toHaveProperty("checked", true);
  await user.click(second);
  expect(second).toHaveProperty("checked", true);
  await user.click(screen.getByRole("checkbox", { name: /見本の家 2/ }));
  await user.click(register());

  await screen.findByText("見本レジデンス 101");
  expect(received.mock.calls[0][0].scans).toEqual([
    { splat_file_id: 7, label: "家の中", is_default: true },
  ]);
});

test("スキャンを選ばずに登録しようとしたら、知らせる", async () => {
  await openForm();
  await screen.findByRole("checkbox", { name: /見本の家 1/ });

  await user.click(register());

  expect(screen.getByRole("alert").textContent).toBe(
    "見せるスキャンを選んでください",
  );
  expect(received).not.toHaveBeenCalled();

  await user.click(screen.getByRole("checkbox", { name: /見本の家 1/ }));
  expect(screen.getByRole("alert").textContent).toBe("");
});

test("続けて 2 回押しても、1 回だけ登録する", async () => {
  await openForm();
  await choose(/見本の家 1/, "家の中");

  register().click();
  register().click();

  await screen.findByText("見本レジデンス 101");
  expect(received).toHaveBeenCalledTimes(1);
});

test("登録できなければ、理由を出して、入力を残す", async () => {
  const detail = "選んだスキャンが見つかりません。画面を読み込み直してください";
  refusal = Response.json({ detail }, { status: 404 });
  await openForm();
  await choose(/見本の家 1/, "家の中");

  await user.click(register());

  expect(await screen.findByText(detail)).toBeTruthy();
  expect(screen.getByLabelText("物件名")).toHaveProperty(
    "value",
    "見本レジデンス 101",
  );
});
