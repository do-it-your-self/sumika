// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../../src/App";
import type { NewProperty, PropertyDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { loggedInUserOptions } from "../../src/authentication/logged-in-user";
import { createQueryClient } from "../../src/query-client";

const user = userEvent.setup();
let saved: PropertyDetail[];
let refusal: Response | undefined;
/** 読み取りの API が、つながらなくなった */
let disconnected: boolean;
/** API が受け取った、登録する物件 */
const received = vi.fn<(property: NewProperty) => void>();

/** API に届いたリクエストの URL */
let requests: string[];
const reads = (path: string) =>
  requests.filter((url) => url.endsWith(path)).length;

/** 会社、登録、一覧の API の代わり。 */
async function answer(request: Request) {
  if (disconnected && request.method === "GET") throw new TypeError("切れた");
  if (request.url.endsWith("/companies/me")) {
    return Response.json({ id: 1, name: "見本不動産" });
  }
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
  const registered = {
    ...property,
    id: 1,
    scans: [],
    image_ids: [],
    categories: [],
    created_at: null,
    updated_at: null,
    overview: {},
  };
  saved = [registered];
  return Response.json(registered, { status: 201 });
}

beforeEach(() => {
  saved = [];
  requests = [];
  refusal = undefined;
  disconnected = false;
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: (request) => {
      requests.push((request as Request).url);
      return answer(request as Request);
    },
  });
});

function open(path = "/company", isCompany = true) {
  const queryClient = createQueryClient();
  // API が失敗したときに、間を空けずに試し直す
  queryClient.setDefaultOptions({
    ...queryClient.getDefaultOptions(),
    queries: { retryDelay: 0 },
  });
  queryClient.setQueryData(loggedInUserOptions.queryKey, {
    email: "company@example.com",
    isCompany,
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

/** 登録中の画面を見せておく分、いつもより長く待つ */
const SLOW = { timeout: 3000 };

const next = () => user.click(screen.getByRole("button", { name: "次へ" }));
const back = () => user.click(screen.getByRole("button", { name: /へ戻る$/ }));
const register = () => screen.getByRole("button", { name: "登録する" });
const seesStep = (name: string) => screen.findByRole("heading", { name });

async function fillProperty() {
  await user.click(await screen.findByRole("link", { name: "物件を登録する" }));
  await user.type(await screen.findByLabelText("物件名"), "見本レジデンス 101");
  await user.type(screen.getByLabelText("住所"), "見本県見本市 1-2-3");
  await user.type(screen.getByLabelText("間取り"), "2LDK");
  await user.type(screen.getByLabelText("広さ（㎡）"), "64.8");
}

async function openScans() {
  await fillProperty();
  await next();
  await user.click(screen.getByRole("radio", { name: "賃貸" }));
  await next();
}

async function choose(scan: RegExp, label: string) {
  await user.click(await screen.findByRole("checkbox", { name: scan }));
  const names = screen.getAllByLabelText("内見の画面に出す名前");
  const empty = names.find((input) => (input as HTMLInputElement).value === "");
  if (!empty) throw new Error("名前の入力欄が増えていない");
  await user.type(empty, label);
}

async function openConfirmation() {
  await openScans();
  await choose(/見本の家 1/, "家の中");
  await next();
  await seesStep("確認");
}

test("物件の管理から順に入力して登録すると、完了を知らせ、戻った物件の管理の一覧に出る", async () => {
  open();
  await openConfirmation();
  expect(screen.getByText("見本県見本市 1-2-3")).toBeTruthy();
  expect(screen.getByText("賃貸", { selector: "dd span" })).toBeTruthy();
  expect(screen.getByText("-", { selector: "dd span" })).toBeTruthy();
  expect(screen.getByText("見本の家 1", { selector: "dd p" })).toBeTruthy();

  await user.click(register());
  await screen.findByRole("heading", { name: "物件を登録しています" });
  await screen.findByRole("heading", { name: "物件を登録しました" }, SLOW);
  expect(received.mock.calls[0][0]).toMatchObject({
    name: "見本レジデンス 101",
    published: true,
    scans: [{ splat_file_id: 7, label: "家の中", is_default: true }],
  });

  await user.click(screen.getByRole("link", { name: "物件の管理へ戻る" }));
  await screen.findByRole("link", { name: /見本レジデンス 101/ });
});

test("一般ユーザーには登録のボタンを出さず、登録の画面からはホームへ送る", async () => {
  saved = [];
  open("/properties/new", false);

  await screen.findByRole("link", { name: "物件一覧", current: "page" });
  expect(screen.queryByRole("link", { name: "物件の管理" })).toBeNull();
  expect(screen.queryByRole("link", { name: "物件を登録する" })).toBeNull();
});

test("誤りのある歩からは進めず、戻っても入力が残る", async () => {
  open();
  await fillProperty();
  const area = screen.getByLabelText("広さ（㎡）");
  await user.clear(area);
  await user.type(area, "0");
  await next();
  expect(screen.getByRole("heading", { name: "物件の情報" })).toBeTruthy();

  await user.clear(area);
  await user.type(area, "70");
  await next();
  await seesStep("価格と公開");
  await user.click(screen.getByRole("radio", { name: "賃貸" }));
  // 後の歩に誤りを残して戻っても、前の歩からは進める
  await user.type(screen.getByLabelText("価格（1 か月、円）"), "十万");
  await back();
  await seesStep("物件の情報");
  expect(area).toHaveProperty("value", "70");
  await user.click(area);
  await next();
  await seesStep("価格と公開");
  await next();
  expect(screen.getByRole("heading", { name: "価格と公開" })).toBeTruthy();
});

test("賃貸か売却かは、自分で選ぶまで先へ進めない", async () => {
  open();
  await fillProperty();
  await next();
  await seesStep("価格と公開");
  const rent = screen.getByRole("radio", { name: "賃貸" });
  const sale = screen.getByRole("radio", { name: "売却" });
  expect(rent).toHaveProperty("checked", false);
  expect(sale).toHaveProperty("checked", false);
  expect(screen.getByLabelText("価格（円）")).toBeTruthy();

  await next();
  expect(screen.getByRole("heading", { name: "価格と公開" })).toBeTruthy();

  await user.click(sale);
  await next();
  await seesStep("スキャン");
});

test("非公開で登録したら、ホームの一覧に出ないことを知らせる", async () => {
  open();
  await fillProperty();
  await next();
  await user.click(screen.getByRole("radio", { name: "売却" }));
  await user.click(screen.getByRole("radio", { name: "非公開" }));
  await next();
  await choose(/見本の家 1/, "家の中");
  await next();
  await user.click(register());

  await screen.findByText(/^ホームの一覧には出ません（非公開）/, {}, SLOW);
});

test("最初に見せるスキャンは選び直せて、外したら、残りの 1 つに戻る", async () => {
  open();
  await openScans();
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
  await next();
  await user.click(register());

  await waitFor(() => expect(received).toHaveBeenCalled());
  expect(received.mock.calls[0][0].scans).toEqual([
    { splat_file_id: 7, label: "家の中", is_default: true },
  ]);
});

test("スキャンを選ばずに進もうとしたら、知らせる", async () => {
  open();
  await openScans();
  await screen.findByRole("checkbox", { name: /見本の家 1/ });

  await next();
  expect(screen.getByRole("alert").textContent).toBe(
    "見せるスキャンを選んでください",
  );

  await user.click(screen.getByRole("checkbox", { name: /見本の家 1/ }));
  expect(screen.getByRole("alert").textContent).toBe("");
});

test("続けて 2 回押しても、1 回だけ登録する", async () => {
  open();
  await openConfirmation();

  register().click();
  register().click();

  await screen.findByRole("heading", { name: "物件を登録しました" }, SLOW);
  expect(received).toHaveBeenCalledTimes(1);
});

test("「次へ」を 2 回続けて押しても、確認を飛ばして登録しない", async () => {
  open();
  await openScans();
  await choose(/見本の家 1/, "家の中");

  await user.dblClick(screen.getByRole("button", { name: "次へ" }));

  await seesStep("確認");
  expect(received).not.toHaveBeenCalled();
});

test("登録できなければ、理由を出して、入力を残したまま戻れる", async () => {
  const detail = "選んだスキャンが見つかりません。画面を読み込み直してください";
  refusal = Response.json({ detail }, { status: 404 });
  open();
  await openConfirmation();
  await user.click(register());

  expect(await screen.findByText(detail)).toBeTruthy();
  await back();
  expect(screen.queryByText(detail)).toBeNull();
  expect(screen.getByLabelText("内見の画面に出す名前")).toHaveProperty(
    "value",
    "家の中",
  );
  expect(screen.getByLabelText("物件名")).toHaveProperty(
    "value",
    "見本レジデンス 101",
  );
});

test("入力の途中で、別のタブから戻ったときの読み直しに失敗しても、入力を残す", async () => {
  open();
  await openScans();
  await choose(/見本の家 1/, "家の中");
  const before = reads("/showable-scans");

  disconnected = true;
  window.dispatchEvent(new Event("visibilitychange"));

  await waitFor(() => expect(reads("/showable-scans")).toBe(before + 4));
  expect(screen.getByLabelText("内見の画面に出す名前")).toHaveProperty(
    "value",
    "家の中",
  );
});

test("何も入力していなければ、最初の歩から、そのまま物件の管理へ戻る", async () => {
  open("/properties/new");
  await seesStep("物件の情報");

  await back();

  await screen.findByRole("heading", { name: "物件の管理" });
});

test("入力があれば、最初の歩から戻る前に確かめ、続けると入力が残る", async () => {
  open();
  await fillProperty();

  await back();
  const dialog = await screen.findByRole("dialog");
  await user.click(
    within(dialog).getByRole("button", { name: "入力を続ける" }),
  );
  expect(screen.queryByRole("dialog")).toBeNull();
  expect(screen.getByLabelText("物件名")).toHaveProperty(
    "value",
    "見本レジデンス 101",
  );

  await back();
  await user.click(
    await screen.findByRole("link", { name: "物件の管理へ戻る" }),
  );
  await screen.findByRole("heading", { name: "物件の管理" });
});

test("戻る矢印を 2 回続けて押しても、1 歩だけ戻る", async () => {
  open();
  await openScans();

  await user.dblClick(screen.getByRole("button", { name: "価格と公開へ戻る" }));

  await seesStep("価格と公開");
});
