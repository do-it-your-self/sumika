// @vitest-environment jsdom
import { QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen } from "@testing-library/react";
import { fetchAuthSession } from "aws-amplify/auth";
import { MemoryRouter } from "react-router";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "../../src/App";
import { createQueryClient } from "../../src/query-client";

vi.mock("aws-amplify/auth");

const TITLE = "ログインの設定が足りません";

beforeEach(() => {
  vi.mocked(fetchAuthSession).mockResolvedValue({});
  vi.stubEnv("VITE_COGNITO_USER_POOL_ID", "");
  vi.stubEnv("VITE_COGNITO_WEB_CLIENT_ID", "");
});

afterEach(() => {
  cleanup();
  vi.unstubAllEnvs();
});

function open(path: string) {
  render(
    <QueryClientProvider client={createQueryClient()}>
      <MemoryRouter initialEntries={[path]}>
        <App />
      </MemoryRouter>
    </QueryClientProvider>,
  );
}

test.each(["/login", "/signup", "/reset-password", "/company"])(
  "%s を開くと、足りない設定の名前と、書く場所を知らせる",
  async (path) => {
    open(path);

    await screen.findByRole("heading", { name: TITLE });
    screen.getByText("VITE_COGNITO_USER_POOL_ID");
    screen.getByText("VITE_COGNITO_WEB_CLIENT_ID");
    screen.getByText("frontend/.env.development.local");
    screen.getByText("frontend/.env");
    expect(screen.queryByRole("button")).toBeNull();
  },
);

test("値のある設定は、足りないものに入れない", async () => {
  vi.stubEnv("VITE_COGNITO_USER_POOL_ID", "ap-northeast-1_TestPool");
  open("/login");

  await screen.findByText("VITE_COGNITO_WEB_CLIENT_ID");
  expect(screen.queryByText("VITE_COGNITO_USER_POOL_ID")).toBeNull();
});

test("ビルドした画面では、設定の名前を見せない", async () => {
  vi.stubEnv("DEV", false);
  open("/login");

  await screen.findByLabelText("パスワード");
  expect(screen.queryByText(TITLE)).toBeNull();
});
