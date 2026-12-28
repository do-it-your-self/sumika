// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../../src/App";
import type { ConversationDetail } from "../../src/api";
import { client } from "../../src/api/client.gen";
import { sendAccessToken } from "../../src/authentication/send-access-token";
import { createQueryClient } from "../../src/query-client";

// 会社の人がログインしたままのブラウザーで、URL を開いた形にする
vi.mock("../../src/authentication/cognito", () => ({
  getLoggedInUser: async () => ({ email: "a@example.com", isCompany: true }),
  getAccessToken: async () => "access-token",
}));
vi.mock("../../src/house-viewer/HouseViewer", () => ({
  default: () => <p>家の中</p>,
}));

const LINK = "Bearer viewing-link:abc_-1:0427";
const CONVERSATION: ConversationDetail = {
  id: 5,
  property_id: 7,
  property_name: "見本の家",
  started_at: "2026-01-01T00:00:00Z",
  messages: [
    { id: 1, role: "user", body: "窓の幅は？", viewpoint: null, circled: null },
    {
      id: 2,
      role: "assistant",
      body: "【一般知識】約 2 m です。",
      paragraphs: [{ text: "約 2 m です。", bases: [] }],
    },
  ],
};

let requests: Request[];
let conversations: ConversationDetail[];

beforeEach(() => {
  requests = [];
  conversations = [];
  vi.stubGlobal("matchMedia", () => ({ matches: true }));
  vi.spyOn(console, "error").mockImplementation(() => {});
  const queryClient = createQueryClient();
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const request = input as Request;
      requests.push(request.clone());
      if (request.headers.get("Authorization") !== LINK) {
        const detail = "URL が使えないか、パスワードが違います";
        return Response.json({ detail }, { status: 404 });
      }
      const { pathname } = new URL(request.url);
      if (pathname === "/api/opened-viewing-link") {
        return Response.json({ property_id: 7 });
      }
      if (pathname === "/api/conversations") {
        return Response.json(conversations);
      }
      if (pathname === "/api/conversations/5") {
        return Response.json(CONVERSATION);
      }
      if (pathname === "/api/properties/7/inquiry-messages") {
        return Response.json([]);
      }
      if (pathname === "/api/properties/7/viewing") {
        return Response.json({
          property_name: "見本の家",
          scan_key: "sample",
          start: { x: 1, y: 1.5, z: 2, yaw: 0, pitch: 0 },
        });
      }
      return new Response("");
    },
  });
  sendAccessToken(queryClient);
  render(
    <MemoryRouter initialEntries={["/viewings/abc_-1"]}>
      <QueryClientProvider client={queryClient}>
        <App />
      </QueryClientProvider>
    </MemoryRouter>,
  );
});

afterEach(() => {
  cleanup();
  client.setConfig({ auth: undefined });
  localStorage.clear();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

async function enter(password: string) {
  const user = userEvent.setup();
  const input = screen.getByRole("textbox", { name: "数字 4 桁" });
  await user.clear(input);
  await user.type(input, password);
  await user.click(screen.getByRole("button", { name: "内見を始める" }));
}

test("パスワードを入れるまで、内見を始めない", async () => {
  await enter("0428");
  expect((await screen.findByRole("alert")).textContent).toBe(
    "URL が使えないか、パスワードが違います",
  );
  expect(screen.queryByText("家の中")).toBeNull();

  // 全角でも受け付ける
  await enter("０４２７");
  expect(await screen.findByText("家の中")).toBeTruthy();
  expect(screen.getByRole("heading", { name: "見本の家" })).toBeTruthy();
});

test("数字 4 桁でなければ、送らずに知らせる", async () => {
  await enter("42");

  expect(screen.getByRole("alert").textContent).toBe(
    "数字 4 桁で入力してください",
  );
  expect(requests).toEqual([]);
});

test("ほかの画面へのリンクを出さず、ログイン中の人のトークンも送らない", async () => {
  await enter("0427");
  await screen.findByText("家の中");

  expect(screen.queryByRole("link")).toBeNull();
  const sent = requests.map(({ headers }) => headers.get("Authorization"));
  expect(new Set(sent)).toEqual(new Set([LINK]));
});

test("前に開いた人の会話を出し、続けて質問できる", async () => {
  conversations = [CONVERSATION];
  await enter("0427");

  expect(await screen.findByText("窓の幅は？")).toBeTruthy();
  expect(screen.getByText("約 2 m です。")).toBeTruthy();

  const user = userEvent.setup();
  await user.click(screen.getByRole("button", { name: "チャット" }));
  await user.type(screen.getByRole("textbox"), "高さは？{Enter}");
  const asked = await vi.waitUntil(() =>
    requests.find(({ url }) => url.includes("/chat")),
  );
  expect(new URL(asked.url).searchParams.get("conversation_id")).toBe("5");
  expect((await asked.json()).history).toEqual([
    { question: "窓の幅は？", answer: "【一般知識】約 2 m です。" },
  ]);
});

test("画面を離れたら、URL とパスワードを忘れる", async () => {
  await enter("0427");
  await screen.findByText("家の中");
  cleanup();

  const { openedLinkCredential } = await import(
    "../../src/viewing-links/opened-link"
  );
  expect(openedLinkCredential()).toBeUndefined();
});
