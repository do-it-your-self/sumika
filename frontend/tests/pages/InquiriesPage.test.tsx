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
import { MemoryRouter, Route, Routes } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import type { InquiryDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { InquiriesPage } from "../../src/pages/InquiriesPage";
import { createQueryClient } from "../../src/query-client";

const TIME = "2026-01-01T00:00:00Z";
const user = userEvent.setup();
let inquiries: InquiryDetail[];
let sent: [string, string][];

function inquiry(
  id: number,
  viewing_link: InquiryDetail["viewing_link"],
): InquiryDetail {
  const body = `質問 ${id}`;
  return {
    id,
    viewing_link,
    messages: [{ id, sender: "viewer", body, created_at: TIME }],
  };
}

function link(id: number, disabled_at: string | null) {
  const token = `token-${id}`;
  return { id, token, password: "0427", created_at: TIME, disabled_at };
}

beforeEach(() => {
  sent = [];
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      const { pathname } = new URL(request.url);
      if (request.method === "GET") {
        expect(pathname).toBe("/api/companies/me/properties/7/inquiries");
        return Response.json(inquiries);
      }
      const { body } = await request.json();
      sent.push([pathname, body]);
      const reply = {
        id: 100,
        sender: "company" as const,
        body,
        created_at: TIME,
      };
      inquiries = inquiries.map((row) => {
        if (pathname !== `/api/companies/me/inquiries/${row.id}/replies`) {
          return row;
        }
        return { ...row, messages: [...row.messages, reply] };
      });
      return Response.json(reply, { status: 201 });
    },
  });
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
});

async function open() {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={["/7"]}>
        <Routes>
          <Route path=":propertyId" element={<InquiriesPage />} />
        </Routes>
      </MemoryRouter>
    </QueryClientProvider>,
  );
  const list = await screen.findByRole("list", { name: "届いた問い合わせ" });
  return [...list.children] as HTMLElement[];
}

test("だれからの問い合わせかを出し、選んだ問い合わせにだけ返信する", async () => {
  inquiries = [inquiry(2, link(5, null)), inquiry(1, null)];
  const [fromLink, fromPerson] = await open();
  expect(within(fromLink).getByText(/に発行した内見用の URL/)).toBeTruthy();
  expect(within(fromLink).getByText(/末尾 oken-5/)).toBeTruthy();
  expect(
    screen.getAllByRole("heading", { level: 4 }).map((h) => h.textContent),
  ).toEqual(["問い合わせ 2", "問い合わせ 1"]);
  expect(within(fromPerson).getByText("ログインした人")).toBeTruthy();
  // パスワードは、ここでは要らない
  expect(screen.queryByText(/0427/)).toBeNull();

  await user.type(within(fromLink).getByRole("textbox"), "はい");
  const button = within(fromLink).getByRole("button", { name: "返信する" });
  button.click();
  button.click();

  await waitFor(() =>
    expect(within(fromLink).getAllByRole("listitem")).toHaveLength(2),
  );
  expect(sent).toEqual([["/api/companies/me/inquiries/2/replies", "はい"]]);
  expect(within(fromPerson).getAllByRole("listitem")).toHaveLength(1);
});

test("無効にした URL の問い合わせは、読めるが、返信は書けない", async () => {
  inquiries = [inquiry(1, link(5, TIME))];
  const [row] = await open();

  expect(within(row).getByText("質問 1")).toBeTruthy();
  expect(within(row).getByText("無効")).toBeTruthy();
  expect(within(row).getByText(/返信しても相手は読めません/)).toBeTruthy();
  expect(within(row).queryByRole("textbox")).toBeNull();
});
