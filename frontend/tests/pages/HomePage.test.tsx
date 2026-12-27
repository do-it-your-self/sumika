// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test } from "vitest";
import { App } from "../../src/App";
import type { PropertyDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { loggedInUserOptions } from "../../src/authentication/logged-in-user";
import { createQueryClient } from "../../src/query-client";

const property: PropertyDetail = {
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

afterEach(cleanup);

/** fetch は、掲載中の物件などを返す API の代わり。 */
function openHome(fetch: () => Promise<Response>) {
  client.setConfig({ baseUrl: "http://localhost", fetch });
  const queryClient = createQueryClient();
  queryClient.setQueryData(loggedInUserOptions.queryKey, {
    email: "person@example.com",
    isCompany: false,
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

/** 中身の無い枠組み。点滅しているか、止まっているかも返す。 */
function findFrames() {
  const frames = document.querySelector("main ul[aria-hidden=true]");
  if (!frames) return null;
  return { isLoading: frames.hasAttribute("data-loading") };
}

test("読み込む間は点滅する枠組みを、物件が無ければ動かない枠組みを出す", async () => {
  let answer = (_: Response) => {};
  openHome(
    () =>
      new Promise((resolve) => {
        const earlier = answer;
        answer = (response) => {
          earlier(response.clone());
          resolve(response);
        };
      }),
  );
  await screen.findByRole("heading", { name: "物件一覧" });
  expect(findFrames()).toEqual({ isLoading: true });

  answer(Response.json([]));
  // 目に見える文は出さないが、読み上げでは伝える
  const message = await screen.findByText("掲載中の物件はまだありません");
  expect(message.className).toBe("sr-only");
  expect(findFrames()).toEqual({ isLoading: false });
});

test("カードを押すと詳細画面へ行ける。検索とお気に入りは、まだ使えない", async () => {
  openHome(async () => Response.json([property]));

  const card = await screen.findByRole("link", { name: /見本レジデンス 101/ });
  expect(card.getAttribute("href")).toBe("/properties/7");
  expect(findFrames()).toBeNull();
  expect(within(card).getByText("-")).toBeTruthy();
  expect(within(card).getByText("賃貸")).toBeTruthy();
  expect(within(card).getByText("月 285,000 円")).toBeTruthy();

  const search = screen.getByRole("searchbox", { name: /準備中/ });
  expect(search).toHaveProperty("disabled", true);
  const favorites = screen.getByRole("button", { name: "お気に入り" });
  expect(favorites).toHaveProperty("disabled", true);
  expect(screen.getByRole("link", { name: "メモの一覧" })).toBeTruthy();
  expect(screen.queryByRole("link", { name: "物件の管理" })).toBeNull();
});
