// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { ViewingLinkDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { ViewingLinksPage } from "../../src/pages/ViewingLinksPage";
import { createQueryClient } from "../../src/query-client";

// jsdom には、ダイアログを開け閉めする動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};
HTMLDialogElement.prototype.close = function close() {
  this.open = false;
};

const LINKS = "/api/companies/me/properties/7/viewing-links";
const QUESTION = "非公開ですが、閲覧できる URL を発行しますか？";

function link(id: number): ViewingLinkDetail {
  return {
    id,
    token: `token-${id}`,
    password: `000${id}`,
    created_at: "2026-01-01T00:00:00Z",
    disabled_at: null,
  };
}

let published: boolean;
let sent: string[];

beforeEach(() => {
  vi.stubEnv("VITE_PUBLIC_SITE_URL", "");
  sent = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const { method, url } = input as Request;
      const { pathname } = new URL(url);
      if (method === "POST") sent.push(pathname);
      if (pathname === LINKS && method === "POST") {
        return Response.json(link(2 + sent.length), { status: 201 });
      }
      if (pathname === LINKS) return Response.json([link(2), link(1)]);
      if (pathname === "/api/companies/me/viewing-links/1/disable") {
        const disabled_at = "2026-01-02T00:00:00Z";
        return Response.json({ ...link(1), disabled_at });
      }
      const listed_at = "2026-01-01T00:00:00Z";
      return Response.json([{ id: 7, name: "見本の家", published, listed_at }]);
    },
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllEnvs();
});

async function open(isPublished: boolean) {
  published = isPublished;
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/7"]}>
        <Routes>
          <Route path=":propertyId" element={<ViewingLinksPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  return screen.findByRole("button", { name: "URL を発行する" });
}

const rows = () =>
  within(screen.getByRole("list", { name: "発行した URL" })).getAllByRole(
    "listitem",
  );

test("公開中の物件では、すぐに発行し、続けて押しても 1 本だけにする", async () => {
  const button = await open(true);
  button.click();
  button.click();

  expect(await screen.findByText("0003")).toBeTruthy();
  expect(sent).toEqual([LINKS]);
  expect(rows()).toHaveLength(3);
});

test("非公開の物件では、確かめてから発行する", async () => {
  const user = userEvent.setup();
  await user.click(await open(false));
  const dialog = screen.getByRole("dialog", { name: QUESTION });

  await user.click(within(dialog).getByRole("button", { name: "やめる" }));
  expect(sent).toEqual([]);

  await user.click(screen.getByRole("button", { name: "URL を発行する" }));
  await user.click(within(dialog).getByRole("button", { name: "発行する" }));
  expect(await screen.findByText("0003")).toBeTruthy();
  expect(sent).toEqual([LINKS]);
});

test("URL とパスワードを、それぞれコピーする", async () => {
  const user = userEvent.setup();
  await open(true);
  const [first] = rows();

  await user.click(within(first).getByRole("button", { name: "URL をコピー" }));
  expect(await navigator.clipboard.readText()).toBe(
    `${window.location.origin}/viewings/token-2`,
  );
  await user.click(
    within(first).getByRole("button", { name: "パスワードをコピー" }),
  );
  expect(await navigator.clipboard.readText()).toBe("0002");
});

test.each(["https://sumika.example", "https://sumika.example/"])(
  "公開のアドレスを %s に設定すると、表示とコピーに使う",
  async (site) => {
    vi.stubEnv("VITE_PUBLIC_SITE_URL", site);
    const user = userEvent.setup();
    await open(true);
    const [first] = rows();

    expect(
      within(first).getByText("https://sumika.example/viewings/token-2"),
    ).toBeTruthy();
    await user.click(
      within(first).getByRole("button", { name: "URL をコピー" }),
    );
    expect(await navigator.clipboard.readText()).toBe(
      "https://sumika.example/viewings/token-2",
    );
  },
);

test("選んだ URL だけを無効にする", async () => {
  const user = userEvent.setup();
  await open(true);
  const [, second] = rows();

  await user.click(within(second).getByRole("button", { name: "無効にする" }));
  const dialog = within(second).getByRole("dialog");
  await user.click(within(dialog).getByRole("button", { name: "無効にする" }));

  expect(await screen.findByText("無効")).toBeTruthy();
  expect(sent).toEqual(["/api/companies/me/viewing-links/1/disable"]);
  expect(screen.queryByText("0001")).toBeNull();
  expect(screen.getByText("0002")).toBeTruthy();
});
