// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { render, screen } from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { expect, test } from "vitest";
import type { PropertyDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { loggedInUserOptions } from "../../src/authentication/logged-in-user";
import { HomePage } from "../../src/pages/HomePage";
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
};

test("カードを押すと内見へ行ける。検索とお気に入りは、まだ使えない", async () => {
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async () => Response.json([property]),
  });
  const queryClient = createQueryClient();
  queryClient.setQueryData(loggedInUserOptions.queryKey, {
    email: "person@example.com",
    isCompany: false,
  });
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter>
        <HomePage />
      </MemoryRouter>
    </QueryClientProvider>,
  );

  const card = await screen.findByRole("link", { name: /見本レジデンス 101/ });
  expect(card.getAttribute("href")).toBe("/properties/7/viewing");
  expect(card.textContent).toContain("画像はありません");
  expect(card.textContent).toContain("賃貸 月 285,000 円");

  const search = screen.getByRole("searchbox", { name: /準備中/ });
  expect(search).toHaveProperty("disabled", true);
  const favorites = screen.getByRole("button", { name: "お気に入り" });
  expect(favorites).toHaveProperty("disabled", true);
  expect(screen.getByRole("link", { name: "メモの一覧" })).toBeTruthy();
  expect(screen.queryByRole("link", { name: "会社の管理画面" })).toBeNull();
});
