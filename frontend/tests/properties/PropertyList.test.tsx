// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import type { ReactNode } from "react";
import { MemoryRouter, Route, Routes, useLocation } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { PropertyDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { PropertyCards } from "../../src/home/PropertyCards";
import { CompanyPage } from "../../src/pages/CompanyPage";
import { createQueryClient } from "../../src/query-client";

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

const user = userEvent.setup();
const PHOTO = new File(["絵"], "外観.jpg", { type: "image/jpeg" });
let property: PropertyDetail;
/** API が受け取ったもの。例：PUT /companies/me/properties/7/thumbnail */
let received: string[];
/** API が、受け取らずに返す返事 */
let refusal: Response | undefined;
/** 画像を受け取り終えるまで待つもの */
let uploading: Promise<void>;
/** 並んでいる絵を、すべて画面に入れる */
let showAll: () => void;

async function answer({ url, method }: Request) {
  const path = new URL(url).pathname.replace("/api", "");
  if (path === "/companies/me") return Response.json({ id: 1, name: "見本" });
  if (path === "/companies/me/properties") return Response.json([property]);
  if (path.endsWith("/publication")) {
    return Response.json({ ...property, published: false });
  }
  received.push(`${method} ${path}`);
  if (refusal) return refusal;
  if (method === "GET") {
    return new Response("絵", { headers: { "Content-Type": "image/jpeg" } });
  }
  await uploading;
  if (method === "PUT") property = { ...property, thumbnail_id: 4 };
  else property = { ...property, thumbnail_id: null };
  return new Response(null, { status: 204 });
}

beforeEach(() => {
  property = {
    id: 7,
    name: "見本レジデンス 101",
    address: "見本県見本市 1-2",
    deal_type: "rent",
    price_yen: 285000,
    layout: "2LDK",
    floor_area_m2: 64.8,
    published: true,
    listed_at: "2026-12-01T00:00:00Z",
    scans: [],
    thumbnail_id: null,
  };
  received = [];
  refusal = undefined;
  uploading = Promise.resolve();
  // jsdom には、この 3 つが無い
  URL.createObjectURL = vi.fn(() => "blob:picture");
  URL.revokeObjectURL = vi.fn();
  const watching = new Set<() => void>();
  showAll = () =>
    act(() => {
      for (const notice of watching) notice();
    });
  vi.stubGlobal(
    "IntersectionObserver",
    class {
      constructor(private callback: (entries: unknown[]) => void) {}
      observe() {
        watching.add(() => this.callback([{ isIntersecting: true }]));
      }
      disconnect() {}
    },
  );
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: (request) => answer(request as Request),
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  vi.restoreAllMocks();
});

/** いま開いている画面の URL */
function Place() {
  return <output>{useLocation().pathname}</output>;
}

function open(page: ReactNode) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company"]}>
        <Place />
        <Routes>
          <Route path="*" element={page} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("画像の所を押すと、内見へ移らずに、サムネイルを選べる", async () => {
  open(<CompanyPage />);
  const input = await screen.findByLabelText("見本レジデンス 101 の画像を選ぶ");
  expect(screen.queryByRole("button", { name: /画像を外す/ })).toBeNull();
  expect(input.closest("a")).toBeNull();

  await user.click(screen.getByText("画像を選ぶ"));
  await user.upload(input, PHOTO);

  await screen.findByLabelText("見本レジデンス 101 の画像を変える");
  expect(screen.getByText("変える")).toBeTruthy();
  expect(screen.getByRole("status").textContent).toBe("/company");
  expect(received).toEqual(["PUT /companies/me/properties/7/thumbnail"]);

  showAll();
  await waitFor(() => expect(document.querySelector("li img")).toBeTruthy());
  expect(received[1]).toBe("GET /property-thumbnails/4");
});

test("画像を送っている間も、公開を切り替えられる", async () => {
  let finish = () => {};
  uploading = new Promise((resolve) => {
    finish = resolve;
  });
  open(<CompanyPage />);
  const input = await screen.findByLabelText("見本レジデンス 101 の画像を選ぶ");
  await user.upload(input, PHOTO);
  await screen.findByText("保存しています");

  await user.click(screen.getByRole("switch"));
  await user.click(screen.getByRole("button", { name: "非公開にする" }));

  await waitFor(() =>
    expect(screen.getByRole("switch").getAttribute("aria-checked")).toBe(
      "false",
    ),
  );
  finish();
  await screen.findByText("変える");
});

test("サムネイルを外す前に、確かめる", async () => {
  property.thumbnail_id = 3;
  const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false);
  open(<CompanyPage />);
  const remove = await screen.findByRole("button", { name: /の画像を外す/ });

  await user.click(remove);
  expect(received).toEqual([]);
  confirm.mockReturnValueOnce(true);
  await user.click(remove);

  await screen.findByText("画像を選ぶ");
  expect(received).toEqual(["DELETE /companies/me/properties/7/thumbnail"]);
  expect(screen.getByRole("status").textContent).toBe("/company");
});

test("画像でないものと、大きすぎるものは、送らずに理由を出す", async () => {
  open(<CompanyPage />);
  const input = await screen.findByLabelText("見本レジデンス 101 の画像を選ぶ");
  const large = new File([], "外観.jpg", { type: "image/jpeg" });
  Object.defineProperty(large, "size", { value: 20 * 1024 * 1024 + 1 });
  const pdf = new File(["%PDF-"], "図面.pdf", { type: "application/pdf" });

  for (const [file, reason] of [
    [pdf, "選べるのは、画像（JPEG、PNG、WebP）だけです"],
    [large, "画像が大きすぎます。20 MB までにしてください"],
  ] as const) {
    fireEvent.change(input, { target: { files: [file] } });
    expect(screen.getByRole("alert").textContent).toBe(reason);
  }
  expect(received).toEqual([]);
});

test("API が断った理由を出し、選び直すと消える", async () => {
  open(<CompanyPage />);
  const input = await screen.findByLabelText("見本レジデンス 101 の画像を選ぶ");
  refusal = Response.json(
    { detail: "画像が壊れていて、開けません" },
    { status: 415 },
  );
  await user.upload(input, PHOTO);
  expect((await screen.findByRole("alert")).textContent).toBe(
    "画像が壊れていて、開けません",
  );

  refusal = undefined;
  await waitFor(() => expect(input).toHaveProperty("disabled", false));
  await user.upload(input, PHOTO);

  await screen.findByText("変える");
  expect(screen.queryByRole("alert")).toBeNull();
});

test("物件一覧のカードは、画面に入ってからサムネイルを読み込む", async () => {
  open(<PropertyCards properties={[{ ...property, thumbnail_id: 3 }]} />);
  expect(screen.queryByText("画像はありません")).toBeNull();
  expect(received).toEqual([]);

  showAll();

  await waitFor(() => expect(document.querySelector("li img")).toBeTruthy());
  expect(received).toEqual(["GET /property-thumbnails/3"]);
});

test("読み込めないサムネイルは、無いときと同じに見せる", async () => {
  refusal = Response.json(
    { detail: "サムネイルが見つかりません" },
    { status: 404 },
  );
  open(<PropertyCards properties={[{ ...property, thumbnail_id: 3 }]} />);
  showAll();

  expect(await screen.findByText("画像はありません")).toBeTruthy();
  expect(received).toHaveLength(1);
});
