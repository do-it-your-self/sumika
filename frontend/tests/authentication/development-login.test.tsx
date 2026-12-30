// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { fetchAuthSession } from "aws-amplify/auth";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../../src/App";
import { client } from "../../src/api/client.gen";
import { sendAccessToken } from "../../src/authentication/send-access-token";
import { createQueryClient } from "../../src/query-client";

vi.mock("aws-amplify/auth");
vi.mock("../../src/pages/CompanyPage", () => ({
  CompanyPage: () => <p>会社の物件</p>,
}));

const user = userEvent.setup();
let tokens: Record<string, string | null>;

beforeEach(() => {
  tokens = {};
  vi.stubEnv("VITE_DEVELOPMENT_LOGIN", "true");
  vi.stubEnv("VITE_COGNITO_USER_POOL_ID", "ap-northeast-1_TestPool");
  vi.stubEnv("VITE_COGNITO_WEB_CLIENT_ID", "test-client");
  vi.mocked(fetchAuthSession).mockResolvedValue({});
  client.setConfig({
    baseUrl: "http://localhost",
    fetch: async (input) => {
      const { url, headers } = input as Request;
      const { pathname } = new URL(url);
      tokens[pathname] = headers.get("Authorization");
      if (
        pathname === "/api/properties" ||
        pathname === "/api/companies/me/inquiry-rooms"
      ) {
        return Response.json([]);
      }
      return Response.json({ id: 1, name: "見本不動産" });
    },
  });
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
  vi.unstubAllGlobals();
});

function open(path: string) {
  const queryClient = createQueryClient();
  sendAccessToken(queryClient);
  render(
    <QueryClientProvider client={queryClient}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

// jsdom には、ダイアログを開く動きが無い
HTMLDialogElement.prototype.showModal = function showModal() {
  this.open = true;
};

test("ログインしなくても、会社の画面を開ける", async () => {
  open("/company");

  await screen.findByText("会社の物件");
  expect(tokens["/api/companies/me"]).toBe("Bearer development-company");
  expect(
    screen.queryByRole("button", { name: /ログアウト|切り替える/ }),
  ).toBeNull();
});

test("マイページに、仮の会社の名前と、ログアウトのボタンを出さない", async () => {
  open("/");
  await user.click(await screen.findByRole("button", { name: "マイページ" }));

  expect(screen.getByRole("dialog", { name: "マイページ" })).toBeTruthy();
  expect(screen.queryByText(/開発用|startup/)).toBeNull();
  expect(
    screen.queryByRole("button", { name: /ログアウト|切り替える/ }),
  ).toBeNull();
  expect(screen.getByRole("button", { name: "閉じる" })).toBeTruthy();
});

test.each([
  ["起動のときに入れていない", () => vi.stubEnv("VITE_DEVELOPMENT_LOGIN", "")],
  ["ビルドした画面", () => vi.stubEnv("DEV", false)],
  [
    "ほかの機器から開いた",
    () =>
      vi.stubGlobal("location", {
        ...window.location,
        hostname: "192.168.0.2",
      }),
  ],
])("%sなら、ログインが要る", async (_name, prepare) => {
  prepare();
  open("/company");

  expect(await screen.findByLabelText("パスワード")).toBeTruthy();
  expect(tokens).toEqual({});
});
