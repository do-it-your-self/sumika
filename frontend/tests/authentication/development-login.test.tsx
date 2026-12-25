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
const reload = vi.fn();
let tokens: Record<string, string | null>;

beforeEach(() => {
  tokens = {};
  reload.mockClear();
  vi.stubGlobal("location", { ...window.location, reload });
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
      if (pathname === "/api/properties") return Response.json([]);
      return Response.json({ id: 1, name: "見本不動産" });
    },
  });
});

afterEach(() => {
  cleanup();
  sessionStorage.clear();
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

/** ボタンを押して切り替え、画面の読み込み直しの代わりに、開き直す。 */
async function switchRole(name: string, path: string) {
  tokens = {};
  await user.click(await screen.findByRole("button", { name }));
  expect(reload).toHaveBeenCalledOnce();
  // 前の役の画面のまま、次の役で API を呼ぶと、断られて警告が出る
  expect(tokens).toEqual({});
  reload.mockClear();
  cleanup();
  open(path);
}

test("ログインしなくても会社の画面を開けて、一般ユーザーにも切り替えられる", async () => {
  open("/company");
  await screen.findByText("会社の物件");
  expect(tokens["/api/companies/me"]).toBe("Bearer development-company");

  await switchRole("一般ユーザーに切り替える", "/company");

  await screen.findByText("ログイン：開発用の一般ユーザー");
  await screen.findByText("掲載中の物件はまだありません");
  expect(tokens["/api/users/me"]).toBe("Bearer development-user");
  await user.click(screen.getByRole("button", { name: "マイページ" }));
  await switchRole("会社に切り替える", "/");
  await screen.findByText("ログイン：開発用の会社");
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
