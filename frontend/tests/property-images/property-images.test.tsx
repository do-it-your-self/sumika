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
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { PropertyDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { PropertyCards } from "../../src/home/PropertyCards";
import { CompanyPropertyPage } from "../../src/pages/CompanyPropertyPage";
import { ListedPropertyPage } from "../../src/pages/ListedPropertyPage";
import { createQueryClient } from "../../src/query-client";

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

const user = userEvent.setup();
const photo = (name: string) => new File(["絵"], name, { type: "image/jpeg" });
let property: PropertyDetail;
/** API が受け取ったもの。例：POST /companies/me/properties/7/images */
let received: string[];
/** API が、受け取らずに返す返事 */
let refusal: Response | undefined;
/** 並んでいる絵を、すべて画面に入れる */
let showAll: () => void;

async function answer({ url, method }: Request) {
  const path = new URL(url).pathname.replace("/api", "");
  if (path.endsWith("/properties")) return Response.json([property]);
  if (path.endsWith("/security-notes")) return Response.json({ notes: [] });
  received.push(`${method} ${path}`);
  if (refusal) return refusal;
  if (method === "GET") {
    return new Response("絵", { headers: { "Content-Type": "image/jpeg" } });
  }
  let image_ids = [...property.image_ids, 10 + property.image_ids.length];
  if (method === "DELETE") {
    image_ids = property.image_ids.filter((id) => !path.endsWith(`/${id}`));
  }
  property = { ...property, image_ids };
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
    image_ids: [],
    categories: [],
    created_at: null,
    updated_at: null,
    overview: {},
  };
  received = [];
  refusal = undefined;
  window.scrollTo = vi.fn();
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

function open(page: ReactNode) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/company/properties/7"]}>
        <Routes>
          <Route path="/company/properties/:propertyId" element={page} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

const findChooser = () => screen.findByLabelText("画像を追加");
const press = async (name: string) =>
  user.click(await screen.findByRole("button", { name }));
/** 大きく出している画像の番号 */
const shown = () => screen.getByText(/^\d+ \/ \d+$/).textContent;

test("何枚か選ぶと、選んだ順に送り、先頭の画像を出す", async () => {
  open(<CompanyPropertyPage />);
  expect(await screen.findByText("-")).toBeTruthy();

  await user.upload(await findChooser(), [
    photo("外観.jpg"),
    photo("居間.jpg"),
  ]);

  await screen.findByText("全 2 枚");
  const add = "POST /companies/me/properties/7/images";
  expect(received).toEqual([add, add, "GET /property-images/10"]);
});

test("ダイアログで、ボタンと矢印キーで切り替える。端まで来たら、反対の端へ回る", async () => {
  property.image_ids = [3, 4, 5];
  open(<CompanyPropertyPage />);
  await press("画像を大きく見る");
  expect(shown()).toBe("1 / 3");

  await press("次の画像");
  expect(shown()).toBe("2 / 3");
  await user.keyboard("{ArrowRight}{ArrowRight}");
  expect(shown()).toBe("1 / 3");
  await press("前の画像");
  expect(shown()).toBe("3 / 3");
  await screen.findByRole("img", { name: "見本レジデンス 101 の画像 3" });
  expect(received).toContain("GET /property-images/5");
});

test("画像を消す前に確かめる。最後の 1 枚を消すと、ダイアログが閉じる", async () => {
  property.image_ids = [3, 4];
  const confirm = vi.spyOn(window, "confirm").mockReturnValueOnce(false);
  open(<CompanyPropertyPage />);
  await press("画像を大きく見る");
  expect(document.activeElement?.ariaLabel).toBe("閉じる");
  await press("次の画像");

  await press("この画像を消す");
  expect(received.filter((row) => row.startsWith("DELETE"))).toEqual([]);
  confirm.mockReturnValue(true);
  await press("この画像を消す");
  await waitFor(() => expect(screen.queryByText("2 / 2")).toBeNull());
  expect(screen.queryByRole("button", { name: "次の画像" })).toBeNull();
  expect(document.activeElement?.ariaLabel).toBe("閉じる");
  await press("この画像を消す");

  await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  expect(received.filter((row) => row.startsWith("DELETE"))).toEqual([
    "DELETE /companies/me/property-images/4",
    "DELETE /companies/me/property-images/3",
  ]);

  await user.upload(await findChooser(), photo("外観.jpg"));
  await screen.findByRole("button", { name: "画像を大きく見る" });
  expect(screen.queryByRole("dialog")).toBeNull();
});

test("物件一覧から開いたときは、画像を足すことも消すこともできない", async () => {
  property.image_ids = [3];
  open(<ListedPropertyPage />);
  await press("画像を大きく見る");

  expect(screen.queryByLabelText("画像を追加")).toBeNull();
  expect(screen.queryByRole("button", { name: "この画像を消す" })).toBeNull();
});

test("画像でないものと、大きすぎるものと、20 枚を超えた分は、送らずに理由を出す", async () => {
  property.image_ids = Array.from({ length: 19 }, (_, index) => index + 1);
  open(<CompanyPropertyPage />);
  const chooser = await findChooser();
  const large = photo("大.jpg");
  Object.defineProperty(large, "size", { value: 20 * 1024 * 1024 + 1 });
  const pdf = new File(["%PDF-"], "図面.pdf", { type: "application/pdf" });

  fireEvent.change(chooser, {
    target: { files: [pdf, large, photo("外観.jpg"), photo("居間.jpg")] },
  });

  expect(
    [...screen.getByRole("alert").children].map((row) => row.textContent),
  ).toEqual([
    "「図面.pdf」は追加できません。画像（JPEG、PNG、WebP）にしてください",
    "「大.jpg」は大きすぎます。1 枚 20 MB までにしてください",
    "画像は 20 枚までなので、1 枚は追加しませんでした",
  ]);
  await screen.findByText("全 20 枚");
});

test("API が断った理由を出し、選び直すと消える", async () => {
  open(<CompanyPropertyPage />);
  const chooser = await findChooser();
  refusal = Response.json(
    { detail: "画像が壊れていて、開けません" },
    { status: 415 },
  );
  await user.upload(chooser, photo("外観.jpg"));
  expect((await screen.findByRole("alert")).textContent).toBe(
    "「外観.jpg」を追加できませんでした。画像が壊れていて、開けません",
  );

  refusal = undefined;
  await waitFor(() => expect(chooser).toHaveProperty("disabled", false));
  await user.upload(chooser, photo("外観.jpg"));

  await screen.findByRole("button", { name: "画像を大きく見る" });
  expect(screen.queryByRole("alert")).toBeNull();
});

test("物件一覧のカードは、画面に入ってから、1 枚目の画像を読み込む", async () => {
  open(<PropertyCards properties={[{ ...property, image_ids: [3, 4] }]} />);
  expect(screen.queryByText("-")).toBeNull();
  expect(received).toEqual([]);

  showAll();

  await waitFor(() => expect(document.querySelector("li img")).toBeTruthy());
  expect(received).toEqual(["GET /property-images/3/thumbnail"]);
});

test("読み込めないサムネイルは、無いときと同じに見せる", async () => {
  refusal = Response.json({ detail: "画像が見つかりません" }, { status: 404 });
  open(<PropertyCards properties={[{ ...property, image_ids: [3, 4] }]} />);
  showAll();

  expect(await screen.findByText("-")).toBeTruthy();
  expect(received).toHaveLength(1);
});
