// @vitest-environment jsdom
import { QueryClient, QueryClientProvider } from "@tanstack/react-query";
import { cleanup, render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { App } from "./App";
import {
  fetchBranches,
  listBranches,
  listServers,
  restart,
  type Server,
  startOnFreePort,
  startOnMainPort,
  stop,
} from "./launcher";

vi.mock("./launcher");

const user = userEvent.setup();
let running: Server[];

beforeEach(() => {
  running = [];
  vi.mocked(listBranches).mockResolvedValue(["main", "feature/a"]);
  vi.mocked(listServers).mockImplementation(async () => running);
});

afterEach(() => {
  cleanup();
  vi.resetAllMocks();
});

function open() {
  render(
    <QueryClientProvider client={new QueryClient()}>
      <App />
    </QueryClientProvider>,
  );
}

function server(branch: string, port: number, process = port): Server {
  return {
    process,
    branch,
    isReady: true,
    isOnMainPort: port === 5173,
    url: `http://localhost:${port}`,
    lanUrl: `http://192.0.2.1:${port}`,
  };
}

function button(name: string) {
  return screen.getByRole<HTMLButtonElement>("button", { name });
}

test("選んだブランチを、空いているポートで起動する", async () => {
  vi.mocked(startOnFreePort).mockImplementation(async (branch) => {
    running = [server(branch, 5174)];
  });
  open();

  await screen.findByText("feature/a");
  await user.selectOptions(screen.getByLabelText("ブランチ"), "feature/a");
  await user.click(button("空いているポートで起動"));

  const link = await screen.findByRole("link", { name: "開く" });
  expect(link.getAttribute("href")).toBe("http://localhost:5174");
  expect(startOnFreePort).toHaveBeenCalledWith("feature/a");
  // 動いているブランチは、もう一度は起動できない
  expect(button("空いているポートで起動").disabled).toBe(true);
});

test("ほかのブランチが main のポートを使っているときだけ、閉じて起動できる", async () => {
  running = [server("feature/b", 5174)];
  open();
  await screen.findByText("feature/b");
  expect(button("main のポートを閉じて起動").disabled).toBe(true);

  running = [server("feature/a", 5173)];
  await user.click(button("停止"));
  await screen.findByText("http://192.0.2.1:5173");
  await user.click(button("main のポートを閉じて起動"));

  expect(stop).toHaveBeenCalledWith("feature/b");
  expect(startOnMainPort).toHaveBeenCalledWith("main");
});

test("動いているブランチを、再起動する", async () => {
  running = [server("feature/b", 5174)];
  open();
  await screen.findByText("feature/b");

  await user.click(button("再起動"));

  expect(restart).toHaveBeenCalledWith("feature/b");
});

test("画面と API につながるまでは、開くリンクを出さない", async () => {
  running = [{ ...server("main", 5173), isReady: false }];
  open();

  await screen.findByText("起動しています");
  expect(screen.queryByRole("link")).toBeNull();
});

test("起動が終わるまでは、もう一度押せない", async () => {
  vi.mocked(startOnFreePort).mockReturnValue(new Promise(() => {}));
  open();

  await user.click(button("空いているポートで起動"));

  expect(button("空いているポートで起動").disabled).toBe(true);
});

test("起動できなければ、理由を出す", async () => {
  running = [server("feature/b", 5173)];
  vi.mocked(startOnMainPort).mockRejectedValue("起動のスクリプトがありません");
  open();
  await screen.findByText("feature/b");

  await user.click(button("main のポートを閉じて起動"));

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("起動のスクリプトがありません");
});

test("同じポートのブランチが並んでいても、止まったものは一覧から消える", async () => {
  const last = server("feature/c", 5174, 2);
  running = [server("feature/a", 5173), server("feature/b", 5174, 1), last];
  open();
  await screen.findByText("feature/c");

  running = [last];
  await user.click(screen.getAllByText("停止")[0]);

  await waitFor(() => expect(screen.getAllByRole("listitem")).toHaveLength(1));
});

test("ブランチを取り込めなければ、理由を出す", async () => {
  vi.mocked(fetchBranches).mockRejectedValue("GitHub につながりません");
  open();

  await user.click(button("更新"));

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toBe("GitHub につながりません");
});
