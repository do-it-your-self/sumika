// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, describe, expect, it } from "vitest";
import type { PropertyDetail } from "../../src/api";
import { listCompanyPropertiesQueryKey } from "../../src/api/@tanstack/react-query.gen";
import { CompanyPage } from "../../src/pages/CompanyPage";

afterEach(cleanup);

function showPage(properties: PropertyDetail[]) {
  // 一覧は先に入れておき、API は呼ばない
  const queryClient = new QueryClient({
    defaultOptions: { queries: { staleTime: Number.POSITIVE_INFINITY } },
  });
  queryClient.setQueryData(listCompanyPropertiesQueryKey(), properties);
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={["/company"]}>
        <Routes>
          <Route path="/company" element={<CompanyPage />} />
          <Route path="/properties/new" element={<p>登録の画面</p>} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

function property(id: string): PropertyDetail {
  return {
    id,
    name: `物件${id}`,
    address: "東京都",
    layout: "1K",
    floor_area_m2: 25,
    deal_type: "rent",
    price_yen: 80000,
    categories: [],
    image_ids: [],
    published: false,
  } as unknown as PropertyDetail;
}

describe("物件の管理", () => {
  it("一覧の末尾に、物件を登録する枠を 1 つだけ出す", () => {
    showPage([property("1"), property("2")]);

    const items = screen.getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(
      within(items[2]).getByRole("link", { name: "物件を登録する" }),
    ).toBeTruthy();
    expect(
      screen.getAllByRole("link", { name: "物件を登録する" }),
    ).toHaveLength(1);
  });

  it("物件が無いときは、登録の枠だけを出し、押すと登録の画面を開く", async () => {
    showPage([]);

    expect(screen.getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByText("登録した物件はまだありません")).toBeTruthy();
    await userEvent.click(screen.getByRole("link", { name: "物件を登録する" }));
    expect(screen.getByText("登録の画面")).toBeTruthy();
  });
});
