// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { PropertyDetail } from "../../src/api";
import { PropertyCards } from "../../src/home/PropertyCards";
import { PropertyList } from "../../src/properties/PropertyList";
import { PropertyHeader } from "../../src/property-detail/PropertyHeader";
import { createQueryClient } from "../../src/query-client";

const PROPERTY: PropertyDetail = {
  id: 7,
  name: "見本レジデンス 101",
  address: "見本県見本市 1-2",
  deal_type: "rent",
  price_yen: 98000,
  layout: "2LDK",
  floor_area_m2: 64.8,
  published: true,
  listed_at: "2026-01-01T00:00:00Z",
  scans: [],
  image_ids: [],
  categories: [
    { id: 1, name: "駅近" },
    { id: 2, name: "いちおし" },
  ],
  created_at: null,
  updated_at: null,
  overview: {},
};

beforeEach(() => {
  window.scrollTo = vi.fn();
});

afterEach(cleanup);

const PLACES: [string, (property: PropertyDetail) => ReactNode][] = [
  ["ホームの一覧", (property) => <PropertyCards properties={[property]} />],
  ["物件の管理", (property) => <PropertyList properties={[property]} />],
  [
    "詳細の見出し",
    (property) => <PropertyHeader property={property} address="/" />,
  ],
];

function open(page: ReactNode) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter>{page}</MemoryRouter>
    </QueryClientProvider>,
  );
}

test.each(PLACES)("%sに、付けたカテゴリーを出す", (_place, show) => {
  open(show(PROPERTY));

  const badges = screen.getByRole("list", { name: "カテゴリー" });
  expect([...badges.children].map(({ textContent }) => textContent)).toEqual([
    "駅近",
    "いちおし",
  ]);
});

test.each(PLACES)(
  "%sで、カテゴリーが無ければ、何も出さない",
  (_place, show) => {
    open(show({ ...PROPERTY, categories: [] }));

    expect(screen.queryByRole("list", { name: "カテゴリー" })).toBeNull();
  },
);
