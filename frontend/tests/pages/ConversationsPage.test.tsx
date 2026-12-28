// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../../src/App";
import type { ConversationDetail, ConversationSummary } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { createQueryClient } from "../../src/query-client";

vi.mock("../../src/authentication/cognito", () => ({
  getLoggedInUser: async () => ({
    email: "person@example.com",
    isCompany: false,
  }),
  logOut: vi.fn(),
}));

const SUMMARY: ConversationSummary = {
  id: 3,
  property_id: 7,
  property_name: "見本レジデンス 101",
  started_at: "2026-01-01T00:00:00Z",
  first_question: "窓の幅は？",
};
const DETAIL: ConversationDetail = {
  id: 3,
  property_id: 7,
  property_name: "見本レジデンス 101",
  started_at: "2026-01-01T00:00:00Z",
  messages: [
    {
      id: 1,
      role: "user",
      body: "窓の幅は？",
      viewpoint: { x: 1, y: 1.5, z: -2, yaw: 0.5, pitch: 0 },
      circled: null,
    },
    {
      id: 5,
      role: "user",
      body: "これは何？",
      viewpoint: { x: 1, y: 1.5, z: -2, yaw: 0.5, pitch: 0 },
      circled: [
        { line: [[0, 0]], object: { object_id: 5, name: "窓 3" } },
        { line: [[0, 0]], object: null },
      ],
    },
    {
      id: 4,
      role: "user",
      body: "視点が残っていない質問",
      viewpoint: null,
      circled: null,
    },
    {
      id: 2,
      role: "assistant",
      body: "窓の幅は約 2.00 m です。",
      paragraphs: [
        {
          text: "約 2.00 m です。",
          bases: [
            {
              type: "fact",
              fact_id: 1,
              name: "窓の幅",
              source: "measured_3dgs",
              objects: [{ object_id: 5, name: "窓 3" }],
            },
          ],
        },
        {
          text: "窓は、ふつう幅で選びます。",
          bases: [{ type: "general_knowledge" }],
        },
      ],
    },
  ],
};

let answers: Record<string, () => Response>;

beforeEach(() => {
  answers = {
    "/api/conversations": () => Response.json([SUMMARY]),
    "/api/conversations/3": () => Response.json(DETAIL),
  };
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (request) =>
      answers[new URL((request as Request).url).pathname](),
  });
});

afterEach(cleanup);

function open(path: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test("一覧から選んだ会話を、答えたときと同じ根拠の札と一緒に読み返せる", async () => {
  open("/conversations");
  await userEvent.click(await screen.findByRole("link", { name: /窓の幅は/ }));

  const menu = screen.getByRole("navigation", { name: "メニュー" });
  expect(within(menu).getByRole("link", { current: "page" }).textContent).toBe(
    "AIチャット履歴",
  );
  expect(await screen.findByText("約 2.00 m です。")).toBeTruthy();
  expect(screen.getByText("測った値：窓の幅")).toBeTruthy();
  expect(screen.getByText("一般知識で補足")).toBeTruthy();
  expect(
    screen
      .getAllByRole("link", { name: "質問した場所を 3D で見る" })
      .map((link) => link.getAttribute("href")),
  ).toEqual([
    "/properties/7/viewing?viewpoint=1,1.5,-2,0.5,0",
    "/properties/7/viewing?viewpoint=1,1.5,-2,0.5,0&conversation=3&question=5",
  ]);
  expect(screen.getByRole("list", { name: "囲んだ所" }).textContent).toBe(
    "窓 3囲んだ所",
  );
  expect(
    screen
      .getByRole("link", { name: "窓 3 を 3D で見る" })
      .getAttribute("href"),
  ).toBe("/properties/7/viewing?object=5");
  expect(
    screen.getByRole("link", { name: "内見する" }).getAttribute("href"),
  ).toBe("/properties/7/viewing");
});

test("掲載が終わった物件の会話は、名前と日時だけを出し、開けない", async () => {
  answers["/api/conversations"] = () =>
    Response.json([{ ...SUMMARY, first_question: null }]);
  open("/conversations");

  await screen.findByRole("heading", { name: "見本レジデンス 101" });
  expect(screen.getByText("物件の掲載が終わったため、読めません")).toBeTruthy();
  expect(screen.getByText(/^2026\/01\/01/)).toBeTruthy();
  expect(screen.queryAllByRole("link", { name: /2026/ })).toEqual([]);
});

test("会話がまだ無ければ、そう知らせる", async () => {
  answers["/api/conversations"] = () => Response.json([]);
  open("/conversations");

  await screen.findByText("会話はまだありません");
});

test("読めない会話なら、すぐに理由を出す", async () => {
  answers["/api/conversations/3"] = () =>
    Response.json({ detail: "この会話は読めません" }, { status: 404 });
  open("/conversations/3");

  expect((await screen.findByRole("alert")).textContent).toBe(
    "この会話は読めません",
  );
});
