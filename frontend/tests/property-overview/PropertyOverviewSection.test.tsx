// @vitest-environment jsdom
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, expect, test } from "vitest";
import type { PropertyDetail, PropertyOverview } from "../../src/api";
import { PropertyOverviewSection } from "../../src/property-overview/PropertyOverviewSection";

afterEach(cleanup);

function open(overview: PropertyOverview, address = "/properties/7") {
  const property: PropertyDetail = {
    id: 7,
    name: "見本の家",
    address: "見本県見本市 1-2",
    deal_type: "rent",
    price_yen: 85000,
    layout: "1LDK",
    floor_area_m2: 40,
    published: true,
    listed_at: "2026-01-01T00:00:00Z",
    scans: [],
    image_ids: [],
    categories: [],
    created_at: null,
    updated_at: null,
    overview,
  };
  return render(
    <MemoryRouter initialEntries={[address]}>
      <PropertyOverviewSection property={property} />
    </MemoryRouter>,
  );
}

const FILLED: PropertyOverview = {
  floor: 3,
  fire_insurance: "2 年 21,500 円",
  structure: "wood",
  equipment: ["wifi"],
};

test("切り替えると、その分けの中身だけを出す", async () => {
  open(FILLED);
  screen.getByText("3 階");
  screen.getByText("2 年 21,500 円");

  await userEvent.click(screen.getByRole("link", { name: "交通と建物" }));

  screen.getByText("木造");
  expect(screen.queryByText("2 年 21,500 円")).toBeNull();
  expect(
    screen
      .getByRole("link", { name: "交通と建物" })
      .getAttribute("aria-current"),
  ).toBe("true");
});

test("URL で、開いておく分けを選べる", () => {
  open(FILLED, "/properties/7?info=equipment");

  screen.getByText("Wi-Fi");
});

test("何も入っていなければ、何も出さない", () => {
  const { container } = open({});

  expect(container.textContent).toBe("");
  expect(screen.queryByRole("navigation")).toBeNull();
});
