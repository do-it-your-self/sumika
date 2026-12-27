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
import { createMemoryRouter } from "react-router";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, test } from "vitest";
import type {
  CategoryDetail,
  PropertyDetail,
  PropertyInformation,
} from "../../src/api";
import { client } from "../../src/api/client.gen";
import { describeTime } from "../../src/describe-time";
import { PropertyInformationPage } from "../../src/pages/PropertyInformationPage";
import { createQueryClient } from "../../src/query-client";

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
  this.dispatchEvent(new Event("close"));
};

const user = userEvent.setup();
const EMPTY = {
  stations: [],
  management_fee_yen: null,
  deposit: null,
  key_money: null,
  guarantee_deposit: null,
  renewal_fee: null,
  fire_insurance: null,
  guarantor_company: null,
  other_costs: null,
  building_type: null,
  structure: null,
  building_floors: null,
  floor: null,
  built_month: null,
  direction: null,
  total_units: null,
  parking: null,
  move_in: null,
  move_in_on: null,
  transaction_role: null,
  contract_type: null,
  contract_period: null,
  conditions: [],
  equipment: [],
};
const FILLED: Required<PropertyDetail["overview"]> = {
  stations: [
    { line: "見本線", name: "見本", walk_minutes: 4 },
    { line: null, name: "見本中央", walk_minutes: null },
  ],
  management_fee_yen: 8000,
  deposit: { unit: "yen", amount: 0 },
  key_money: { unit: "months", amount: 1.5 },
  guarantee_deposit: { unit: "yen", amount: 50000 },
  renewal_fee: { unit: "months", amount: 1 },
  fire_insurance: "2 年 21,500 円",
  guarantor_company: "必要（初回 30%）",
  other_costs: "鍵交換 16,500 円",
  building_type: "mansion",
  structure: "rc",
  building_floors: 10,
  floor: 3,
  built_month: "2018-10",
  direction: "south",
  total_units: 1200,
  parking: "なし",
  move_in: "scheduled",
  move_in_on: "2027-03-01",
  transaction_role: "broker",
  contract_type: "ordinary_lease",
  contract_period: "2 年",
  conditions: ["pets_negotiable", "two_people"],
  equipment: ["separate_bath", "elevator"],
};
const BASICS = {
  name: "見本の家",
  address: "見本県見本市 1-2",
  deal_type: "rent" as const,
  price_yen: 98000,
  layout: "2LDK",
  floor_area_m2: 64.8,
};

let property: PropertyDetail;
let sent: PropertyInformation[];
let refusal: Response | undefined;
let known: CategoryDetail[];
let created: string[];
let categoryRefusal: Response | undefined;

beforeEach(() => {
  property = {
    ...BASICS,
    id: 7,
    published: true,
    listed_at: "2026-01-01T00:00:00Z",
    scans: [],
    image_ids: [],
    categories: [],
    created_at: "2026-01-02T03:04:00+09:00",
    updated_at: "2026-02-03T04:05:00+09:00",
    overview: EMPTY,
  };
  sent = [];
  refusal = undefined;
  known = [
    { id: 1, name: "駅近" },
    { id: 2, name: "いちおし" },
    { id: 3, name: "駅直結" },
  ];
  created = [];
  categoryRefusal = undefined;
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      if (request.url.endsWith("/categories")) return answerCategories(request);
      if (request.method !== "PUT") return Response.json([property]);
      const body = await request.json();
      sent.push(body);
      if (refusal) return refusal;
      const categories = known.filter(({ id }) =>
        body.category_ids.includes(id),
      );
      property = { ...property, ...body, categories };
      return Response.json(property);
    },
  });
});

afterEach(cleanup);

async function answerCategories(request: Request) {
  if (request.method === "GET") return Response.json(known);
  const { name } = await request.json();
  created.push(name);
  if (categoryRefusal) return categoryRefusal;
  const category = { id: known.length + 1, name };
  known = [...known, category];
  return Response.json(category, { status: 201 });
}

/** 読むだけの形で開く。 */
async function view() {
  const router = createMemoryRouter(
    [
      { path: "/before", element: <p>前の画面</p> },
      {
        path: "/company/properties/:propertyId/information",
        element: <PropertyInformationPage />,
      },
    ],
    {
      initialEntries: ["/before", "/company/properties/7/information"],
      initialIndex: 1,
    },
  );
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("button", { name: "Edit" });
  return router;
}

/** 「Edit」を押して、フォームを開く。 */
async function open() {
  const router = await view();
  await press("Edit");
  return router;
}

const press = (name: string) =>
  user.click(screen.getByRole("button", { name }));

const form = () => screen.queryByRole("form", { name: "物件の情報" });
const recorded = (label: string) =>
  screen.getByText(label).nextElementSibling?.textContent;

test("開くと、入力欄は出さずに、情報と日時を出す", async () => {
  property.overview = FILLED;
  await view();

  expect(form()).toBeNull();
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.getByRole("region", { name: "物件の情報" })).toBeTruthy();
  expect(recorded("登録日時")).toBe(describeTime("2026-01-02T03:04:00+09:00"));
  expect(recorded("最終変更日時")).toBe(
    describeTime("2026-02-03T04:05:00+09:00"),
  );
});

test("日時の記録も、詳しい情報も無い物件は、そう出す", async () => {
  property.created_at = null;
  property.updated_at = null;
  await view();

  expect(recorded("登録日時")).toBe("-");
  expect(recorded("最終変更日時")).toBe("-");
  // 日時の 2 つと、詳しい情報の代わり
  expect(screen.getAllByText("-", { selector: "dd, p" })).toHaveLength(3);
});

test("何も入れていなければ、確かめずにやめる", async () => {
  await open();
  expect(form()).toBeTruthy();

  await press("やめる");

  expect(form()).toBeNull();
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("入力の途中でやめるときは確かめ、やめたら、入力は残さない", async () => {
  await open();
  await user.type(screen.getByLabelText("駐車場"), "空きあり");

  await press("やめる");
  await screen.findByRole("dialog", {
    name: "保存しないで、編集をやめますか？",
  });
  await press("入力を続ける");
  expect(screen.getByDisplayValue("空きあり")).toBeTruthy();

  await press("やめる");
  await press("保存しないでやめる");
  expect(form()).toBeNull();
  await press("Edit");
  expect(screen.getByLabelText<HTMLInputElement>("駐車場").value).toBe("");
  expect(sent).toEqual([]);
});

test("保存すると、読むだけの形に戻り、直した内容を出す", async () => {
  await open();
  await user.type(screen.getByLabelText("駐車場"), "空きあり");

  await press("保存する");

  await screen.findByText("保存しました");
  expect(form()).toBeNull();
  await user.click(screen.getByRole("link", { name: "交通と建物" }));
  expect(screen.getByText("空きあり")).toBeTruthy();
});

test("入っている情報を、変えずに保存すると、同じものを送る", async () => {
  property.overview = FILLED;
  await open();

  await press("保存する");

  await screen.findByText("保存しました");
  expect(sent).toEqual([{ ...BASICS, overview: FILLED, category_ids: [] }]);
});

test("空のままでも保存できる", async () => {
  await open();

  await press("保存する");

  await screen.findByText("保存しました");
  expect(sent).toEqual([{ ...BASICS, overview: EMPTY, category_ids: [] }]);
});

test("物件の名前、駅、費用、設備を入れて保存する", async () => {
  await open();
  const name = screen.getByLabelText("物件名");
  await user.clear(name);
  await user.type(name, "新しい名前");
  await press("駅を追加");
  await press("駅を追加");
  await press("駅 1 を外す");
  await user.type(screen.getByLabelText("駅"), "見本駅");
  await user.type(screen.getByLabelText("徒歩（分）"), "４");
  await user.selectOptions(screen.getByLabelText("敷金の決め方"), "なし");
  await user.selectOptions(screen.getByLabelText("礼金の決め方"), "か月分");
  await user.type(screen.getByLabelText("礼金（か月分）"), "0.5");
  await user.click(screen.getByLabelText("オートロック"));

  await press("保存する");

  await screen.findByText("保存しました");
  expect(sent).toEqual([
    {
      ...BASICS,
      name: "新しい名前",
      category_ids: [],
      overview: {
        ...EMPTY,
        stations: [{ line: null, name: "見本駅", walk_minutes: 4 }],
        deposit: { unit: "yen", amount: 0 },
        key_money: { unit: "months", amount: 0.5 },
        equipment: ["auto_lock"],
      },
    },
  ]);
});

test("部屋の階が建物より上なら、送らずに知らせる", async () => {
  await open();
  await user.type(screen.getByLabelText("建物の階数"), "3");
  await user.type(screen.getByLabelText("部屋の階"), "4");

  await press("保存する");

  expect(screen.getByRole("alert").textContent).toMatch(/^部屋の階が/);
  expect(sent).toEqual([]);
});

test("返事を待たずに 2 回押しても、1 回だけ送る", async () => {
  await open();
  const button = screen.getByRole("button", { name: "保存する" });
  fireEvent.click(button);
  fireEvent.click(button);

  await screen.findByText("保存しました");
  expect(sent).toHaveLength(1);
});

test("失敗したら理由を出し、入力を残す", async () => {
  refusal = Response.json({ detail: "物件が見つかりません" }, { status: 404 });
  await open();
  await user.type(screen.getByLabelText("駐車場"), "なし");

  await press("保存する");

  await screen.findByText("物件が見つかりません");
  expect(screen.getByLabelText<HTMLInputElement>("駐車場").value).toBe("なし");
});

test("入力の途中で戻ろうとすると確かめ、続けることも、移ることもできる", async () => {
  const router = await open();
  await user.type(screen.getByLabelText("駐車場"), "空きあり");

  await waitFor(() => router.navigate(-1));
  await screen.findByRole("dialog", {
    name: "保存しないで、ほかの画面へ移りますか？",
  });
  await press("入力を続ける");
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.getByDisplayValue("空きあり")).toBeTruthy();

  await waitFor(() => router.navigate(-1));
  await screen.findByRole("dialog");
  await press("保存しないで移る");
  await screen.findByText("前の画面");
  expect(sent).toEqual([]);
});

test("保存したあとは、確かめずに移る", async () => {
  const router = await open();
  await user.type(screen.getByLabelText("駐車場"), "空きあり");
  await press("保存する");
  await screen.findByText("保存しました");

  await waitFor(() => router.navigate(-1));

  await screen.findByText("前の画面");
});

/** フォームを開き、カテゴリーを選ぶダイアログも開く。 */
async function openCategories() {
  const router = await open();
  await press("カテゴリーの追加");
  await screen.findByRole("button", { name: "駅近" });
  return router;
}

const searchBox = () =>
  screen.getByRole<HTMLInputElement>("textbox", { name: "カテゴリーを検索" });
/** ダイアログに並ぶカテゴリー */
const choices = () =>
  [...document.querySelectorAll("[aria-pressed]")].map(
    ({ textContent }) => textContent,
  );
/** 編集画面に出ている、付けたカテゴリー */
const attached = () =>
  [...document.querySelectorAll("form [aria-label=カテゴリー] li")].map(
    ({ textContent }) => textContent,
  );

test("カテゴリーを作った順に並べ、付け外しして、保存する", async () => {
  property.categories = [known[1]];
  await openCategories();
  expect(document.activeElement).toBe(searchBox());
  expect(choices()).toEqual(["駅近", "いちおし", "駅直結"]);
  expect(attached()).toEqual(["いちおし"]);

  await press("駅直結");
  await press("駅近");
  expect(attached()).toEqual(["駅近", "いちおし", "駅直結"]);
  await press("いちおし");
  expect(attached()).toEqual(["駅近", "駅直結"]);
  await press("閉じる");
  expect(screen.queryByRole("dialog")).toBeNull();
  await press("保存する");

  await screen.findByText("保存しました");
  expect(sent[0].category_ids).toEqual([1, 3]);
});

test("検索で絞り込み、同じ名前があるときは、作るボタンを出さない", async () => {
  await openCategories();

  await user.type(searchBox(), "駅");
  expect(choices()).toEqual(["駅近", "駅直結"]);
  expect(screen.getByRole("button", { name: "「駅」を作る" })).toBeTruthy();

  await user.type(searchBox(), "近 ");
  expect(choices()).toEqual(["駅近"]);
  expect(screen.queryByRole("button", { name: /を作る$/ })).toBeNull();
});

test("無い言葉は、その場で作って付ける。2 回押しても、1 つだけ作る", async () => {
  await openCategories();
  await user.type(searchBox(), " 庭付き ");
  const button = screen.getByRole("button", { name: "「庭付き」を作る" });
  fireEvent.click(button);
  fireEvent.click(button);

  const added = await screen.findByRole("button", { name: "庭付き" });
  expect(added.getAttribute("aria-pressed")).toBe("true");
  expect(created).toEqual(["庭付き"]);
  expect(attached()).toEqual(["庭付き"]);
  expect(document.activeElement).toBe(searchBox());
});

test("ほかで先に作られていたら、理由を出し、それを選べるようにする", async () => {
  await openCategories();
  categoryRefusal = Response.json(
    { detail: "「庭付き」は、もうあります" },
    { status: 409 },
  );
  known = [...known, { id: 4, name: "庭付き" }];
  await user.type(searchBox(), "庭付き");
  await press("「庭付き」を作る");

  await screen.findByText("「庭付き」は、もうあります");
  await screen.findByRole("button", { name: "庭付き" });
  expect(screen.queryByRole("button", { name: /を作る$/ })).toBeNull();
  expect(attached()).toEqual([]);
});

test("検索しただけなら、確かめずにやめる。選んだあとは確かめる", async () => {
  await openCategories();
  await user.type(searchBox(), "駅");
  await press("閉じる");
  await press("やめる");
  expect(form()).toBeNull();

  await press("Edit");
  await press("カテゴリーの追加");
  await user.click(await screen.findByRole("button", { name: "駅近" }));
  await press("閉じる");
  await press("やめる");
  await press("保存しないでやめる");
  expect(sent).toEqual([]);
  await press("Edit");
  expect(attached()).toEqual([]);
});
