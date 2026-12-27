// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, useLocation } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { PropertyDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { CompanyPage } from "../../src/pages/CompanyPage";
import { createQueryClient } from "../../src/query-client";

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

const HIDDEN: PropertyDetail = {
  id: 7,
  name: "見本の家",
  address: "見本県見本市 1-2",
  deal_type: "rent",
  price_yen: 98000,
  layout: "2LDK",
  floor_area_m2: 64.8,
  published: false,
  listed_at: "2026-01-01T00:00:00Z",
  scans: [],
  image_ids: [],
  categories: [],
  created_at: null,
  updated_at: null,
  overview: {},
};
const PUBLICATION = "/api/companies/me/properties/7/publication";

let property: PropertyDetail;
let sent: unknown[];
let save: (body: { published: boolean }) => Promise<Response>;

beforeEach(() => {
  property = HIDDEN;
  sent = [];
  save = async (body) => Response.json({ ...property, ...body });
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      const { pathname } = new URL(request.url);
      if (pathname === PUBLICATION) {
        const body = await request.json();
        sent.push(body);
        return save(body);
      }
      if (pathname === "/api/companies/me/properties") {
        return Response.json([property, { ...HIDDEN, id: 8, name: "隣の家" }]);
      }
      return Response.json({ id: 1, name: "見本不動産" });
    },
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

function Address() {
  return <output>{useLocation().pathname}</output>;
}

/** 物件の管理を開いて、スイッチを押す。 */
async function openAndPress() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company"]}>
        <CompanyPage />
        <Address />
      </MemoryRouter>
    </QueryClientProvider>,
  );
  await userEvent.click(await findSwitch());
}

const findSwitch = () =>
  screen.findByRole("switch", { name: "見本の家 の公開" });
const isOn = async () =>
  (await findSwitch()).getAttribute("aria-checked") === "true";
const press = (name: string) =>
  userEvent.click(screen.getByRole("button", { name }));

test("スイッチを押し、ダイアログで確かめると、公開になる", async () => {
  await openAndPress();
  screen.getByRole("dialog", { name: "「見本の家」を公開しますか？" });
  expect(await isOn()).toBe(false);
  expect(sent).toEqual([]);

  await press("公開する");

  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(await isOn()).toBe(true);
  expect(screen.getByText("公開中")).toBeTruthy();
  expect(sent).toEqual([{ published: true }]);
  // ほかの物件は変わらず、内見へも移らない
  expect(
    screen
      .getByRole("switch", { name: "隣の家 の公開" })
      .getAttribute("aria-checked"),
  ).toBe("false");
  expect(screen.getByRole("status").textContent).toBe("/company");
});

test("公開中の物件は、確かめてから非公開にする", async () => {
  property = { ...HIDDEN, published: true };
  await openAndPress();
  screen.getByRole("dialog", { name: "「見本の家」を非公開にしますか？" });

  await press("非公開にする");

  await waitFor(async () => expect(await isOn()).toBe(false));
  expect(sent).toEqual([{ published: false }]);
});

test("ダイアログでやめると、何も送らず、スイッチは元のまま", async () => {
  await openAndPress();
  await press("やめる");

  expect(screen.queryByRole("dialog")).toBeNull();
  expect(await isOn()).toBe(false);
  expect(sent).toEqual([]);
});

test("掲載を始める日時が先なら、待たずに出ることを知らせる", async () => {
  property = { ...HIDDEN, listed_at: "2099-01-10T00:00:00Z" };
  await openAndPress();

  screen.getByText(/2099.* から掲載」の予定を待たずに/);
});

test("返事を待たずに 2 回押しても、1 回だけ送る", async () => {
  await openAndPress();
  const button = screen.getByRole("button", { name: "公開する" });
  fireEvent.click(button);
  fireEvent.click(button);

  await waitFor(async () => expect(await isOn()).toBe(true));
  expect(sent).toHaveLength(1);
});

test("失敗したら理由を出し、スイッチは元のまま。もう一度開くと、理由は消える", async () => {
  save = async () =>
    Response.json({ detail: "物件が見つかりません" }, { status: 404 });
  await openAndPress();
  await press("公開する");

  expect((await screen.findByRole("alert")).textContent).toBe(
    "物件が見つかりません",
  );
  expect(await isOn()).toBe(false);

  await press("やめる");
  await userEvent.click(await findSwitch());
  await waitFor(() => expect(screen.queryByRole("alert")).toBeNull());
});

test("つながらなければ、試し直すように知らせる", async () => {
  save = async () => {
    throw new TypeError("つながらない");
  };
  await openAndPress();
  await press("公開する");

  await screen.findByText(/^切り替えられませんでした/);
  expect(await isOn()).toBe(false);
});
